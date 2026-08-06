# syntax=docker/dockerfile:1

# --- build stage: compile a static Go binary for linux/amd64 ---
FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
# no go.sum yet (stdlib-only module); `go mod download` is a no-op.
COPY . .
RUN CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build \
    -trimpath -ldflags="-s -w" \
    -o /out/llamafile-generator .

# --- runtime stage: distroless, nonroot, just the binary ---
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/llamafile-generator /llamafile-generator
# HF Spaces expects the app on this port (set via README front-matter app_port).
EXPOSE 7860
USER nonroot
ENTRYPOINT ["/llamafile-generator"]
