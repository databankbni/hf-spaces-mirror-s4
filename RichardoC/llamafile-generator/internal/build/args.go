// Package build plans and streams a llamafile: it computes the full ZIP
// layout from known sizes, generates the minimal .args, and emits the
// byte-exact aligned ZIP64 archive to an io.Writer in two passes (CRC first,
// then data) without touching disk.
package build

import (
	"strings"

	"llamafile-generator/internal/hf"
)

// Mode controls how .args is generated.
type Mode string

const (
	ModeAuto   Mode = "auto"   // minimal args derived from shape
	ModeCustom Mode = "custom" // user-supplied .args verbatim
)

// ArgsSpec is the user input that shapes the .args file.
type ArgsSpec struct {
	Mode       Mode
	CustomArgs string   // full .args text (ModeCustom); one arg per line
	ExtraArgs  []string // extra args appended before "..." (ModeAuto)
}

// BuildArgs produces the .args file bytes. The format is one CLI argument per
// line, with a trailing literal "..." line that llamafile replaces with
// runtime CLI args.
//
// In ModeAuto the args are minimal: just `-m /zip/<main>.gguf` (+
// `--mmproj /zip/<mmproj>.gguf` for multimodal), any extra args, then `...`.
// In ModeCustom the user's text is used verbatim (split into lines; a trailing
// "..." is appended only if the user didn't already include one).
func BuildArgs(shape hf.Shape, spec ArgsSpec) []byte {
	if spec.Mode == ModeCustom && strings.TrimSpace(spec.CustomArgs) != "" {
		lines := splitArgLines(spec.CustomArgs)
		if !hasTrailingDots(lines) {
			lines = append(lines, "...")
		}
		return []byte(strings.Join(lines, "\n") + "\n")
	}

	var lines []string
	lines = append(lines, "-m", "/zip/"+shape.Main.Name)
	if shape.Mmproj != nil {
		lines = append(lines, "--mmproj", "/zip/"+shape.Mmproj.Name)
	}
	for _, a := range spec.ExtraArgs {
		if strings.TrimSpace(a) == "" {
			continue
		}
		lines = append(lines, a)
	}
	lines = append(lines, "...")
	return []byte(strings.Join(lines, "\n") + "\n")
}

// splitArgLines splits the custom args text into one argument per line,
// dropping blank lines and surrounding whitespace.
func splitArgLines(s string) []string {
	var out []string
	for _, line := range strings.Split(s, "\n") {
		line = strings.TrimSpace(line)
		if line != "" {
			out = append(out, line)
		}
	}
	return out
}

func hasTrailingDots(lines []string) bool {
	return len(lines) > 0 && lines[len(lines)-1] == "..."
}

// ParseExtraArgs splits the "extra args" textarea into individual args, one
// per line (blank lines trimmed).
func ParseExtraArgs(s string) []string {
	return splitArgLines(s)
}
