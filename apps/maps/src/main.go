package main

// kitmap: offline map server for the emergency drive.
// Serves the MapLibre viewer, vector/raster tiles straight out of .pmtiles
// files, GeoJSON overlays, and place/address search from a SQLite FTS5 index.
// Listens only on 127.0.0.1. No network access is needed or attempted.

import (
	"database/sql"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"math"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"unicode"

	_ "modernc.org/sqlite"
)

var (
	archives = map[string][]*pmArchive{} // group name -> archives, most detailed first
	db       *sql.DB
	mapsDir  string
)

func main() {
	dir := flag.String("maps", "", "path to the drive's maps/ folder (default: auto-detect)")
	port := flag.Int("port", 8081, "port to listen on (127.0.0.1 only)")
	noBrowser := flag.Bool("no-browser", false, "do not open a web browser")
	flag.Parse()

	mapsDir = *dir
	if mapsDir == "" {
		mapsDir = autodetect()
	}
	if mapsDir == "" {
		log.Fatal("could not find the maps folder; pass -maps /path/to/maps")
	}
	log.Printf("maps folder: %s", mapsDir)

	tiles, _ := filepath.Glob(filepath.Join(mapsDir, "tiles", "*.pmtiles"))
	for _, p := range tiles {
		a, err := openPM(p)
		if err != nil {
			log.Printf("skip %s: %v", p, err)
			continue
		}
		// "basemap@north-america-z15.pmtiles" joins group "basemap"; files in a group are
		// stacked so the most detailed archive that has a tile wins.
		name := strings.TrimSuffix(filepath.Base(p), ".pmtiles")
		if i := strings.IndexByte(name, '@'); i > 0 {
			name = name[:i]
		}
		archives[name] = append(archives[name], a)
		log.Printf("tiles: %s <- %s (z%d-%d)", name, filepath.Base(p), a.h.MinZoom, a.h.MaxZoom)
	}
	for _, g := range archives {
		sort.SliceStable(g, func(i, j int) bool { return g[i].h.MaxZoom > g[j].h.MaxZoom })
	}

	dbPath := filepath.Join(mapsDir, "search", "places.sqlite")
	if _, err := os.Stat(dbPath); err == nil {
		var err error
		db, err = sql.Open("sqlite", "file:"+filepath.ToSlash(dbPath)+"?mode=ro&immutable=1")
		if err != nil {
			log.Printf("search disabled: %v", err)
			db = nil
		} else {
			db.SetMaxOpenConns(4)
			log.Printf("search index: %s", dbPath)
		}
	} else {
		log.Printf("search index not found at %s (search disabled)", dbPath)
	}

	mux := http.NewServeMux()
	mux.HandleFunc("/tiles/", handleTile)
	mux.HandleFunc("/api/tilesets", handleTilesets)
	mux.HandleFunc("/api/search", handleSearch)
	mux.HandleFunc("/api/overlays", handleOverlays)
	mux.Handle("/overlays/", http.StripPrefix("/overlays/", http.FileServer(http.Dir(filepath.Join(mapsDir, "overlays")))))
	mux.Handle("/", noCache(http.FileServer(http.Dir(filepath.Join(mapsDir, "viewer")))))

	addr := fmt.Sprintf("127.0.0.1:%d", *port)
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		log.Printf("port %d busy (%v); maybe the map server is already running.", *port, err)
		if !*noBrowser {
			openBrowser(fmt.Sprintf("http://localhost:%d/", *port))
		}
		os.Exit(0)
	}
	url := fmt.Sprintf("http://localhost:%d/", *port)
	log.Printf("Offline maps running at %s  (close this window or press Ctrl+C to stop)", url)
	if !*noBrowser {
		go openBrowser(url)
	}
	log.Fatal(http.Serve(ln, mux))
}

func noCache(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-cache")
		h.ServeHTTP(w, r)
	})
}

func autodetect() string {
	cands := []string{}
	if exe, err := os.Executable(); err == nil {
		d := filepath.Dir(exe)
		for i := 0; i < 5; i++ {
			cands = append(cands, filepath.Join(d, "maps"), d)
			d = filepath.Dir(d)
		}
	}
	if wd, err := os.Getwd(); err == nil {
		cands = append(cands, wd, filepath.Join(wd, "maps"))
	}
	for _, c := range cands {
		if st, err := os.Stat(filepath.Join(c, "viewer", "index.html")); err == nil && !st.IsDir() {
			return c
		}
	}
	return ""
}

func openBrowser(url string) {
	var cmd *exec.Cmd
	switch runtime.GOOS {
	case "darwin":
		cmd = exec.Command("open", url)
	case "windows":
		cmd = exec.Command("rundll32", "url.dll,FileProtocolHandler", url)
	default:
		cmd = exec.Command("xdg-open", url)
	}
	_ = cmd.Start()
}

var tileTypes = map[uint8]struct{ ext, mime string }{
	1: {"mvt", "application/vnd.mapbox-vector-tile"},
	2: {"png", "image/png"},
	3: {"jpg", "image/jpeg"},
	4: {"webp", "image/webp"},
	5: {"avif", "image/avif"},
}

// /tiles/{name}/{z}/{x}/{y}.{ext}
func handleTile(w http.ResponseWriter, r *http.Request) {
	parts := strings.Split(strings.TrimPrefix(r.URL.Path, "/tiles/"), "/")
	if len(parts) != 4 {
		http.NotFound(w, r)
		return
	}
	group := archives[parts[0]]
	if len(group) == 0 {
		http.NotFound(w, r)
		return
	}
	ystr := parts[3]
	if i := strings.IndexByte(ystr, '.'); i >= 0 {
		ystr = ystr[:i]
	}
	z, e1 := strconv.Atoi(parts[1])
	x, e2 := strconv.Atoi(parts[2])
	y, e3 := strconv.Atoi(ystr)
	if e1 != nil || e2 != nil || e3 != nil || z < 0 || z > 30 || x < 0 || y < 0 {
		http.Error(w, "bad tile path", 400)
		return
	}
	var b []byte
	var a *pmArchive
	for _, cand := range group {
		t, err := cand.Tile(uint8(z), uint32(x), uint32(y))
		if err != nil {
			http.Error(w, err.Error(), 500)
			return
		}
		if t != nil {
			b, a = t, cand
			break
		}
	}
	w.Header().Set("Access-Control-Allow-Origin", "*")
	if b == nil {
		w.WriteHeader(http.StatusNoContent)
		return
	}
	if tt, ok := tileTypes[a.h.TileType]; ok {
		w.Header().Set("Content-Type", tt.mime)
	}
	if a.h.TileCompression == 2 {
		w.Header().Set("Content-Encoding", "gzip")
	}
	w.Header().Set("Cache-Control", "public, max-age=86400")
	w.Write(b)
}

func handleTilesets(w http.ResponseWriter, r *http.Request) {
	out := map[string]any{}
	for name, g := range archives {
		a := g[0]
		minz := a.h.MinZoom
		b := []float64{a.h.MinLon, a.h.MinLat, a.h.MaxLon, a.h.MaxLat}
		for _, o := range g[1:] {
			if o.h.MinZoom < minz {
				minz = o.h.MinZoom
			}
			b = []float64{math.Min(b[0], o.h.MinLon), math.Min(b[1], o.h.MinLat), math.Max(b[2], o.h.MaxLon), math.Max(b[3], o.h.MaxLat)}
		}
		ext := "bin"
		if tt, ok := tileTypes[a.h.TileType]; ok {
			ext = tt.ext
		}
		out[name] = map[string]any{
			"minzoom": minz, "maxzoom": a.h.MaxZoom, "bounds": b, "files": len(g),
			"center": []float64{a.h.CenterLon, a.h.CenterLat, float64(a.h.CenterZoom)},
			"tiles":  fmt.Sprintf("/tiles/%s/{z}/{x}/{y}.%s", name, ext),
			"type":   ext,
		}
	}
	writeJSON(w, out)
}

func handleOverlays(w http.ResponseWriter, r *http.Request) {
	files, _ := filepath.Glob(filepath.Join(mapsDir, "overlays", "*.geojson"))
	names := []string{}
	for _, f := range files {
		names = append(names, filepath.Base(f))
	}
	sort.Strings(names)
	writeJSON(w, names)
}

type hit struct {
	Name   string  `json:"name"`
	Kind   string  `json:"kind"`
	Detail string  `json:"detail"`
	Lat    float64 `json:"lat"`
	Lon    float64 `json:"lon"`
	Zoom   float64 `json:"zoom"`
	score  float64
}

func ftsQuery(q string) string {
	toks := strings.FieldsFunc(strings.ToLower(q), func(r rune) bool {
		return !(unicode.IsLetter(r) || unicode.IsDigit(r))
	})
	out := []string{}
	for _, t := range toks {
		if exp, ok := abbrev[t]; ok {
			out = append(out, `("`+t+`"* OR "`+exp+`")`)
		} else {
			out = append(out, `"`+t+`"*`)
		}
	}
	return strings.Join(out, " AND ")
}

// common US/Canada address abbreviations -> the spelled-out form OSM uses
var abbrev = map[string]string{
	"n": "north", "s": "south", "e": "east", "w": "west",
	"ne": "northeast", "nw": "northwest", "se": "southeast", "sw": "southwest",
	"st": "street", "ave": "avenue", "av": "avenue", "rd": "road", "dr": "drive", "blvd": "boulevard",
	"pl": "place", "ct": "court", "ln": "lane", "hwy": "highway", "pkwy": "parkway", "cir": "circle",
	"ter": "terrace", "sq": "square", "mt": "mount", "ft": "fort", "pt": "point", "hosp": "hospital",
	"sta": "station", "elem": "elementary", "hs": "high", "jct": "junction", "fwy": "freeway",
}

func handleSearch(w http.ResponseWriter, r *http.Request) {
	if db == nil {
		writeJSON(w, []hit{})
		return
	}
	q := strings.TrimSpace(r.URL.Query().Get("q"))
	fq := ftsQuery(q)
	if fq == "" {
		writeJSON(w, []hit{})
		return
	}
	lat, _ := strconv.ParseFloat(r.URL.Query().Get("lat"), 64)
	lon, _ := strconv.ParseFloat(r.URL.Query().Get("lon"), 64)
	hasCenter := r.URL.Query().Get("lat") != ""
	rows, err := db.Query(`SELECT p.name, p.kind, p.detail, p.lat, p.lon, p.zoom, p.importance, bm25(fts, 10.0, 1.0)
		FROM fts JOIN places p ON p.id = fts.rowid WHERE fts MATCH ? ORDER BY bm25(fts, 10.0, 1.0) - p.importance LIMIT 2500`, fq)
	if err != nil {
		http.Error(w, err.Error(), 500)
		return
	}
	defer rows.Close()
	hits := []hit{}
	ql := strings.ToLower(q)
	for rows.Next() {
		var h hit
		var imp, bm float64
		if err := rows.Scan(&h.Name, &h.Kind, &h.Detail, &h.Lat, &h.Lon, &h.Zoom, &imp, &bm); err != nil {
			continue
		}
		h.score = -bm/4 + imp*1.5
		if strings.ToLower(h.Name) == ql {
			h.score += 3
		} else if strings.HasPrefix(strings.ToLower(h.Name), ql) {
			h.score += 1.5
		}
		if hasCenter {
			d := haversineKm(lat, lon, h.Lat, h.Lon)
			h.score -= math.Log10(1+d) * 1.2
		}
		hits = append(hits, h)
	}
	sort.SliceStable(hits, func(i, j int) bool { return hits[i].score > hits[j].score })
	// drop near-duplicates: same name within 3 km of a better-ranked hit
	out := []hit{}
	for _, h := range hits {
		dup := false
		for _, o := range out {
			if strings.EqualFold(o.Name, h.Name) && haversineKm(o.Lat, o.Lon, h.Lat, h.Lon) < 3 {
				dup = true
				break
			}
		}
		if !dup {
			out = append(out, h)
		}
		if len(out) >= 40 {
			break
		}
	}
	writeJSON(w, out)
}

func haversineKm(lat1, lon1, lat2, lon2 float64) float64 {
	const R = 6371.0
	p1, p2 := lat1*math.Pi/180, lat2*math.Pi/180
	dp, dl := (lat2-lat1)*math.Pi/180, (lon2-lon1)*math.Pi/180
	a := math.Sin(dp/2)*math.Sin(dp/2) + math.Cos(p1)*math.Cos(p2)*math.Sin(dl/2)*math.Sin(dl/2)
	return 2 * R * math.Asin(math.Sqrt(a))
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(v)
}
