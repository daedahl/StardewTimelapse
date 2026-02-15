#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SAVES_DIR="$(dirname "$SCRIPT_DIR")"
VENV="$SCRIPT_DIR/.venv"

usage() {
    echo "Usage: $(basename "$0") [-g|-m|-b] <SaveDirName>"
    echo ""
    echo "Render a farm timelapse from a git-tracked Stardew Valley save."
    echo ""
    echo "Options:"
    echo "  -g    Output GIF only"
    echo "  -m    Output MP4 only"
    echo "  -b    Output both GIF and MP4 (default)"
    echo ""
    echo "The save directory is looked up in: $SAVES_DIR/"
    echo "Output goes to: $SCRIPT_DIR/output/<SaveDirName>/"
    echo ""
    echo "Available saves:"
    for d in "$SAVES_DIR"/*/; do
        d="$(basename "$d")"
        [[ "$d" == "farm-timelapse" || "$d" == ".claude" ]] && continue
        if [ -d "$SAVES_DIR/$d/.git" ]; then
            commits=$(git -C "$SAVES_DIR/$d" rev-list --count HEAD 2>/dev/null || echo "?")
            echo "  $d  ($commits commits)"
        fi
    done
    exit 1
}

# Parse flags
MODE="both"
while getopts "gmb" opt; do
    case "$opt" in
        g) MODE="gif" ;;
        m) MODE="mp4" ;;
        b) MODE="both" ;;
        *) usage ;;
    esac
done
shift $((OPTIND - 1))

# Require save name
if [ $# -lt 1 ]; then
    usage
fi

SAVE_NAME="$1"
SAVE_REPO="$SAVES_DIR/$SAVE_NAME"

# Validate save directory
if [ ! -d "$SAVE_REPO" ]; then
    echo "Error: save directory not found: $SAVE_REPO" >&2
    exit 1
fi

if [ ! -d "$SAVE_REPO/.git" ]; then
    echo "Error: $SAVE_REPO is not a git repository" >&2
    exit 1
fi

# Validate save file exists in git
if ! git -C "$SAVE_REPO" show HEAD:"$SAVE_NAME" > /dev/null 2>&1; then
    echo "Error: save file '$SAVE_NAME' not found in git history" >&2
    exit 1
fi

# Check venv
if [ ! -f "$VENV/bin/activate" ]; then
    echo "Error: Python venv not found at $VENV" >&2
    echo "Run: python3 -m venv $VENV && $VENV/bin/pip install lxml Pillow imageio-ffmpeg" >&2
    exit 1
fi

# Activate venv
source "$VENV/bin/activate"

FRAMES_DIR="$SCRIPT_DIR/frames/$SAVE_NAME"
OUTPUT_DIR="$SCRIPT_DIR/output/$SAVE_NAME"

echo "=== Farm Timelapse: $SAVE_NAME ==="
echo "Save repo:  $SAVE_REPO"
echo "Frames dir: $FRAMES_DIR"
echo "Output dir: $OUTPUT_DIR"
echo "Mode:       $MODE"
echo ""

# Step 1: Extract assets if needed
ASSETS_DIR="$SCRIPT_DIR/assets"
if [ ! -d "$ASSETS_DIR" ] || [ -z "$(ls -A "$ASSETS_DIR" 2>/dev/null)" ]; then
    echo "--- Extracting game assets ---"
    python "$SCRIPT_DIR/extract_assets.py"
    echo ""
fi

# Step 2: Render frames
echo "--- Rendering frames ---"
python "$SCRIPT_DIR/farm_timelapse.py" \
    --save-repo "$SAVE_REPO" \
    --save-file "$SAVE_NAME" \
    --frames-dir "$FRAMES_DIR"
echo ""

# Step 3: Animate
echo "--- Assembling animation ---"
ANIMATE_FLAGS="--frames-dir $FRAMES_DIR --output-dir $OUTPUT_DIR"
case "$MODE" in
    gif)  python "$SCRIPT_DIR/animate.py" $ANIMATE_FLAGS --gif-only ;;
    mp4)  python "$SCRIPT_DIR/animate.py" $ANIMATE_FLAGS --mp4-only ;;
    both) python "$SCRIPT_DIR/animate.py" $ANIMATE_FLAGS ;;
esac

echo ""
echo "=== Done! Output in $OUTPUT_DIR/ ==="
ls -lh "$OUTPUT_DIR/"
