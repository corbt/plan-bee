package main

// Minimal read-only PMTiles v3 reader (spec: github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md).

import (
	"bytes"
	"compress/gzip"
	"encoding/binary"
	"errors"
	"io"
	"os"
	"sort"
	"sync"
)

type pmHeader struct {
	RootOffset, RootLength         uint64
	MetaOffset, MetaLength         uint64
	LeafOffset, LeafLength         uint64
	DataOffset, DataLength         uint64
	InternalCompression            uint8
	TileCompression                uint8
	TileType                       uint8
	MinZoom, MaxZoom               uint8
	MinLon, MinLat, MaxLon, MaxLat float64
	CenterZoom                     uint8
	CenterLon, CenterLat           float64
}

type pmEntry struct {
	TileID    uint64
	Offset    uint64
	Length    uint32
	RunLength uint32
}

type pmArchive struct {
	f      *os.File
	h      pmHeader
	root   []pmEntry
	mu     sync.Mutex
	leaves map[uint64][]pmEntry // small cache of leaf directories by offset
	order  []uint64
}

func openPM(path string) (*pmArchive, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	buf := make([]byte, 127)
	if _, err := f.ReadAt(buf, 0); err != nil {
		f.Close()
		return nil, err
	}
	if string(buf[0:7]) != "PMTiles" || buf[7] != 3 {
		f.Close()
		return nil, errors.New("not a PMTiles v3 file")
	}
	le := binary.LittleEndian
	h := pmHeader{
		RootOffset: le.Uint64(buf[8:]), RootLength: le.Uint64(buf[16:]),
		MetaOffset: le.Uint64(buf[24:]), MetaLength: le.Uint64(buf[32:]),
		LeafOffset: le.Uint64(buf[40:]), LeafLength: le.Uint64(buf[48:]),
		DataOffset: le.Uint64(buf[56:]), DataLength: le.Uint64(buf[64:]),
		InternalCompression: buf[97], TileCompression: buf[98], TileType: buf[99],
		MinZoom: buf[100], MaxZoom: buf[101],
		MinLon:     float64(int32(le.Uint32(buf[102:]))) / 1e7,
		MinLat:     float64(int32(le.Uint32(buf[106:]))) / 1e7,
		MaxLon:     float64(int32(le.Uint32(buf[110:]))) / 1e7,
		MaxLat:     float64(int32(le.Uint32(buf[114:]))) / 1e7,
		CenterZoom: buf[118],
		CenterLon:  float64(int32(le.Uint32(buf[119:]))) / 1e7,
		CenterLat:  float64(int32(le.Uint32(buf[123:]))) / 1e7,
	}
	a := &pmArchive{f: f, h: h, leaves: map[uint64][]pmEntry{}}
	a.root, err = a.readDir(h.RootOffset, h.RootLength)
	if err != nil {
		f.Close()
		return nil, err
	}
	return a, nil
}

func (a *pmArchive) decompress(b []byte, c uint8) ([]byte, error) {
	switch c {
	case 0, 1:
		return b, nil
	case 2:
		r, err := gzip.NewReader(bytes.NewReader(b))
		if err != nil {
			return nil, err
		}
		defer r.Close()
		return io.ReadAll(r)
	default:
		return nil, errors.New("unsupported internal compression (only none/gzip)")
	}
}

func (a *pmArchive) readDir(off, length uint64) ([]pmEntry, error) {
	raw := make([]byte, length)
	if _, err := a.f.ReadAt(raw, int64(off)); err != nil {
		return nil, err
	}
	b, err := a.decompress(raw, a.h.InternalCompression)
	if err != nil {
		return nil, err
	}
	r := bytes.NewReader(b)
	n, err := binary.ReadUvarint(r)
	if err != nil {
		return nil, err
	}
	es := make([]pmEntry, n)
	var last uint64
	for i := range es {
		v, _ := binary.ReadUvarint(r)
		last += v
		es[i].TileID = last
	}
	for i := range es {
		v, _ := binary.ReadUvarint(r)
		es[i].RunLength = uint32(v)
	}
	for i := range es {
		v, _ := binary.ReadUvarint(r)
		es[i].Length = uint32(v)
	}
	for i := range es {
		v, err := binary.ReadUvarint(r)
		if err != nil {
			return nil, err
		}
		if v == 0 && i > 0 {
			es[i].Offset = es[i-1].Offset + uint64(es[i-1].Length)
		} else {
			es[i].Offset = v - 1
		}
	}
	return es, nil
}

func findEntry(es []pmEntry, id uint64) (pmEntry, bool) {
	i := sort.Search(len(es), func(i int) bool { return es[i].TileID > id }) - 1
	if i < 0 {
		return pmEntry{}, false
	}
	e := es[i]
	if e.RunLength == 0 { // leaf directory pointer
		return e, true
	}
	if id-e.TileID < uint64(e.RunLength) {
		return e, true
	}
	return pmEntry{}, false
}

func (a *pmArchive) leaf(off uint64, length uint32) ([]pmEntry, error) {
	a.mu.Lock()
	if es, ok := a.leaves[off]; ok {
		a.mu.Unlock()
		return es, nil
	}
	a.mu.Unlock()
	es, err := a.readDir(a.h.LeafOffset+off, uint64(length))
	if err != nil {
		return nil, err
	}
	a.mu.Lock()
	a.leaves[off] = es
	a.order = append(a.order, off)
	if len(a.order) > 512 {
		delete(a.leaves, a.order[0])
		a.order = a.order[1:]
	}
	a.mu.Unlock()
	return es, nil
}

// Tile returns the raw (still tile-compressed) bytes, or nil if absent.
func (a *pmArchive) Tile(z uint8, x, y uint32) ([]byte, error) {
	if z < a.h.MinZoom || z > a.h.MaxZoom {
		return nil, nil
	}
	id := zxyToID(z, x, y)
	es := a.root
	for depth := 0; depth < 4; depth++ {
		e, ok := findEntry(es, id)
		if !ok {
			return nil, nil
		}
		if e.RunLength > 0 {
			b := make([]byte, e.Length)
			if _, err := a.f.ReadAt(b, int64(a.h.DataOffset+e.Offset)); err != nil {
				return nil, err
			}
			return b, nil
		}
		var err error
		es, err = a.leaf(e.Offset, e.Length)
		if err != nil {
			return nil, err
		}
	}
	return nil, nil
}

func zxyToID(z uint8, x, y uint32) uint64 {
	var acc uint64
	for t := uint8(0); t < z; t++ {
		acc += uint64(1) << (2 * t)
	}
	n := uint64(1) << z
	tx, ty := uint64(x), uint64(y)
	var d uint64
	for s := n / 2; s > 0; s /= 2 {
		var rx, ry uint64
		if tx&s > 0 {
			rx = 1
		}
		if ty&s > 0 {
			ry = 1
		}
		d += s * s * ((3 * rx) ^ ry)
		if ry == 0 {
			if rx == 1 {
				tx = n - 1 - tx
				ty = n - 1 - ty
			}
			tx, ty = ty, tx
		}
	}
	return acc + d
}
