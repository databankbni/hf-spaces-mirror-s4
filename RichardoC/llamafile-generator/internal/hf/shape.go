package hf

import (
	"fmt"
	"net/http"
	"regexp"
	"sort"
	"strings"
)

// shardSuffixRe matches the "-00001-of-00013" shard suffix on a GGUF basename
// (without the .gguf extension). Used to group shards and to strip the suffix
// when deriving the .llamafile filename.
var shardSuffixRe = regexp.MustCompile(`-\d{5}-of-\d{5}$`)

// shardIndexRe captures the shard index from a basename like
// "Qwen3-32B-BF16-00001-of-00002.gguf".
var shardIndexRe = regexp.MustCompile(`-(\d{5})-of-\d{5}\.gguf$`)

// IsMmproj reports whether a GGUF basename looks like a multimodal projector
// file (llama.cpp convention: "mmproj" in the name).
func IsMmproj(name string) bool {
	return strings.Contains(strings.ToLower(name), "mmproj")
}

// DetectShape classifies a set of .gguf files (from one directory) into a
// model shape and selects which files to embed. It receives ALL files from
// the directory listing (not just GGUFs) so it can give helpful error
// messages when the user points at a non-GGUF repo.
func DetectShape(files []File) (Shape, error) {
	// Filter to .gguf files.
	var ggufs []File
	for _, f := range files {
		if strings.HasSuffix(f.Name, ".gguf") {
			ggufs = append(ggufs, f)
		}
	}
	if len(ggufs) == 0 {
		return Shape{}, noGGUFError(files)
	}
	files = ggufs

	// Partition into mmproj and non-mmproj.
	var main, mmproj []File
	for _, f := range files {
		if IsMmproj(f.Name) {
			mmproj = append(mmproj, f)
		} else {
			main = append(main, f)
		}
	}

	// Group non-mmproj files by shard prefix.
	type shardGroup struct {
		prefix string
		files  []File
	}
	groups := map[string]*shardGroup{}
	var singles []File
	for _, f := range main {
		base := strings.TrimSuffix(f.Name, ".gguf")
		if loc := shardSuffixRe.FindStringIndex(base); loc != nil {
			prefix := base[:loc[0]]
			g := groups[prefix]
			if g == nil {
				g = &shardGroup{prefix: prefix}
				groups[prefix] = g
			}
			g.files = append(g.files, f)
		} else {
			singles = append(singles, f)
		}
	}

	// Find a shard group with >=2 files (a true split). If multiple exist,
	// pick the largest by shard count.
	var splitGroup *shardGroup
	for _, g := range groups {
		if len(g.files) >= 2 {
			if splitGroup == nil || len(g.files) > len(splitGroup.files) {
				splitGroup = g
			}
		}
	}
	// If a "shard group" has exactly 1 file, treat it as a single (the
	// -00001-of-00001 pattern is sometimes used even for unsplit models).

	var shape Shape

	// Mmproj selection: at most one.
	if len(mmproj) > 0 {
		shape.Mmproj = &mmproj[0]
	}

	switch {
	case splitGroup != nil:
		// Sort shards by index ascending.
		shards := append([]File(nil), splitGroup.files...)
		sort.Slice(shards, func(i, j int) bool {
			return shardIndex(shards[i].Name) < shardIndex(shards[j].Name)
		})
		shape.Kind = ShapeSplit
		for i := range shards {
			shape.Shards = append(shape.Shards, &shards[i])
		}
		shape.Main = shape.Shards[0]
	case len(singles) == 1:
		shape.Kind = ShapeSingle
		shape.Main = &singles[0]
		if shape.Mmproj != nil {
			shape.Kind = ShapeMultimodal
		}
	case len(singles) == 0 && shape.Mmproj != nil:
		return Shape{}, fmt.Errorf("found a mmproj gguf but no main model gguf at that path")
	default:
		return Shape{}, fmt.Errorf("multiple candidate .gguf files at that path (%d); specify the exact file, e.g. owner/repo:path/<name>.gguf", len(singles))
	}

	// Build All in a stable order: main (or shards) first, then mmproj.
	shape.All = shape.All[:0]
	if splitGroup != nil {
		for i := range shape.Shards {
			shape.All = append(shape.All, shape.Shards[i])
		}
	} else {
		shape.All = append(shape.All, shape.Main)
	}
	if shape.Mmproj != nil {
		shape.All = append(shape.All, shape.Mmproj)
	}
	for _, f := range shape.All {
		shape.Total += f.Size
	}
	return shape, nil
}

// noGGUFError builds a helpful error when no .gguf files were found in the
// directory listing. If the directory contains .safetensors or PyTorch .bin
// weights, it tells the user to use a -GGUF repo (the most common mistake).
func noGGUFError(allFiles []File) error {
	hasSafetensors := false
	hasBin := false
	for _, f := range allFiles {
		if IsSafetensors(f.Name) {
			hasSafetensors = true
		}
		if IsBinModel(f.Name) {
			hasBin = true
		}
	}
	if hasSafetensors || hasBin {
		return fmt.Errorf("no .gguf files found at that path — this repo contains %s weights, not GGUF. Use a GGUF quantized repo instead, e.g.:\n  unsloth/<model>-GGUF  (search huggingface.co for your model name + GGUF)\n  Try: unsloth/Qwen3.5-0.8B-GGUF  or  unsloth/Qwen3.5-0.8B-GGUF:Q3_K_S",
			weightType(hasSafetensors, hasBin))
	}
	if len(allFiles) == 0 {
		return fmt.Errorf("no files found at that path — check the model reference is correct. If the model is in a subdirectory, include it (e.g. owner/repo:Q8_0)")
	}
	return fmt.Errorf("no .gguf files found at that path. If the GGUFs are in a subdirectory, include it in the reference (e.g. owner/repo:Q8_0)")
}

func weightType(st, bin bool) string {
	if st && bin {
		return "safetensors/.bin"
	}
	if st {
		return "safetensors"
	}
	return "PyTorch .bin"
}

func shardIndex(name string) int {
	m := shardIndexRe.FindStringSubmatch(name)
	if m == nil {
		return 0
	}
	var n int
	fmt.Sscanf(m[1], "%d", &n)
	return n
}

// Resolve is a convenience that parses a reference, lists the GGUFs in the
// referenced path (or the parent directory of an explicit file), and detects
// the shape. It is the primary entry point for the rest of the app.
func Resolve(client *http.Client, ref string) (Ref, Shape, error) {
	r, files, err := ResolveFiles(client, ref)
	if err != nil {
		return r, Shape{}, err
	}
	files, err = RestrictToExplicit(files, ExplicitFileName(r))
	if err != nil {
		return r, Shape{}, err
	}
	shape, err := DetectShape(files)
	if err != nil {
		return r, Shape{}, err
	}
	if explicit := ExplicitFileName(r); explicit != "" && !IsMmproj(explicit) && shape.Main != nil && shape.Main.Name != explicit {
		return r, Shape{}, fmt.Errorf("explicit file %q not selected as the main model (resolved main is %q)", explicit, shape.Main.Name)
	}
	return r, shape, nil
}

// ExplicitFileName returns the basename of the explicit .gguf file in
// ref.Path, or "" if the ref points at a directory or root.
func ExplicitFileName(r Ref) string {
	if r.Path != "" && strings.HasSuffix(r.Path, ".gguf") {
		return baseName(r.Path)
	}
	return ""
}

// ResolveFiles parses a reference and lists every .gguf in the referenced
// directory (or the parent directory of an explicit file), before any
// restriction or shape detection. Callers that need to override the mmproj
// selection can search this raw listing.
func ResolveFiles(client *http.Client, ref string) (Ref, []File, error) {
	r, err := ParseRef(ref)
	if err != nil {
		return Ref{}, nil, err
	}
	dir := r.Path
	if dir != "" && strings.HasSuffix(dir, ".gguf") {
		if i := strings.LastIndex(dir, "/"); i >= 0 {
			dir = dir[:i]
		} else {
			dir = ""
		}
	}
	files, err := ListAllFiles(client, r.Owner, r.Repo, dir)
	if err != nil {
		return r, nil, err
	}
	return r, files, nil
}

// RestrictToExplicit narrows a directory listing to the explicit file the
// user asked for, plus its shard siblings (if it is a shard) and any mmproj
// file. If explicit is "", files is returned unchanged.
func RestrictToExplicit(files []File, explicit string) ([]File, error) {
	if explicit == "" {
		return files, nil
	}
	var out []File
	prefix := ""
	if base := strings.TrimSuffix(explicit, ".gguf"); shardSuffixRe.FindStringIndex(base) != nil {
		if loc := shardSuffixRe.FindStringIndex(base); loc != nil {
			prefix = base[:loc[0]]
		}
	}
	for _, f := range files {
		if f.Name == explicit {
			out = append(out, f)
			continue
		}
		if prefix != "" {
			fb := strings.TrimSuffix(f.Name, ".gguf")
			if loc := shardSuffixRe.FindStringIndex(fb); loc != nil && fb[:loc[0]] == prefix {
				out = append(out, f)
				continue
			}
		}
		if IsMmproj(f.Name) {
			out = append(out, f)
		}
	}
	if len(out) == 0 {
		return nil, fmt.Errorf("file %q not found at that path", explicit)
	}
	return out, nil
}
