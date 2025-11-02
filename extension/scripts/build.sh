#!/bin/bash -e

# ==============================================================================
# SCRIPT FUNCTIONS
# ==============================================================================

function compile_resources() {
	echo "--- [DEBUG] Running compile_resources function ---" >&2
	echo "Creating resource xml..."

	cat <<-EOF > "$RESOURCE_XML"
		<?xml version='1.0' encoding='UTF-8'?>
		<gresources>
		  <gresource>
				$(find data/ -type f | while read -r FILE; do
					echo "    <file>${FILE#"data/"}</file>"
				done)
		  </gresource>
		</gresources>
	EOF

	echo "Resource xml created."
	echo "Compiling resources..."

	glib-compile-resources \
		--generate "$RESOURCE_XML" \
		--sourcedir="data" \
		--target="$RESOURCE_TARGET"

	echo "Resources compiled."
}

function compile_translations() {
	echo "--- [DEBUG] Running compile_translations function ---" >&2
	echo "Compiling translations..."

	for PO_FILE in po/*.po; do
		LANG=$(basename "$PO_FILE" .po)
		mkdir -p "$JS_DIR/locale/$LANG/LC_MESSAGES"
		msgfmt -c "$PO_FILE" -o "$JS_DIR/locale/$LANG/LC_MESSAGES/$UUID.mo"
	done

	echo "Translations compiled."
}

function build_extension_package() {
    echo "--- [DEBUG] Running build_extension_package function ---" >&2
	if [ "$USING_TYPESCRIPT" = "true" ]; then
        if [ -z "$NPM_PATH" ]; then echo "FATAL: NPM_PATH not set" >&2; exit 1; fi

        # --- NEW DEBUG BLOCK ---
        echo "--- [NPM CHECK DEBUG] ---" >&2
        echo "  - About to run: '$NPM_PATH -v'" >&2

        # We will capture stdout and stderr to see the exact error
        NPM_VERSION_OUTPUT=$("$NPM_PATH" -v 2>&1)
        NPM_EXIT_CODE=$? # Capture the exit code of the command

        echo "  - Exit Code: $NPM_EXIT_CODE" >&2
        echo "  - Command Output (stdout/stderr):" >&2
        echo "$NPM_VERSION_OUTPUT" | sed 's/^/    /' >&2
        echo "-------------------------" >&2
        # --- END DEBUG BLOCK ---

		if [ $NPM_EXIT_CODE -ne 0 ]; then
			echo "FATAL ERROR: npm not found at '$NPM_PATH' or failed to execute. Can't compile TypeScript files. Exiting..." >&2
			exit 1
		fi

        # The output directory is an absolute path, so this check is safe
		if [ -d "$TYPESCRIPT_OUT_DIR" ]; then
			echo "--- [DEBUG] Output directory '$TYPESCRIPT_OUT_DIR' exists. Removing it. ---" >&2
			rm -rf "$TYPESCRIPT_OUT_DIR"
			echo "Done."
		fi

		if ! (find . -maxdepth 1 -type d | grep -q "node_modules"); then
			echo "Installing dependencies from NPM..."
			"$NPM_PATH" install > /dev/null
			echo "Dependencies installed."
		fi

		echo "Compiling TypeScript files..."
		if find scripts/ -type f | grep -q "esbuild.js"; then
            echo "--- [DEBUG] esbuild.js found. Running: node ./scripts/esbuild.js '$TYPESCRIPT_OUT_DIR' ---" >&2
			node ./scripts/esbuild.js "$TYPESCRIPT_OUT_DIR"
		else
            echo "--- [DEBUG] esbuild.js not found. Running: '$NPX_PATH' tsc --outDir '$TYPESCRIPT_OUT_DIR' ---" >&2
			"$NPX_PATH" tsc --outDir "$TYPESCRIPT_OUT_DIR"
		fi
		echo "Done."

		if find src/ -type f | grep -qv ".ts"; then
			echo "Copying non-TypeScript src files to the output directory..."
			(
				cd src/
				find . -type f ! -name '*.ts' | while read -r FILE; do
                    # This is the final, robust fix using 'install -D'
                    DESTINATION_FILE="$TYPESCRIPT_OUT_DIR/$FILE"

                    echo "--- [FINAL INSTALL DEBUG] ---" >&2
                    echo "  - CWD inside subshell: '$(pwd)'" >&2
                    echo "  - File to install (\$FILE): '$FILE'" >&2
                    echo "  - ABSOLUTE Destination file: '$DESTINATION_FILE'" >&2
                    echo "  - FINAL FULL COMMAND: install -D '$FILE' '$DESTINATION_FILE'" >&2
                    echo "--------------------------" >&2

					install -D "$FILE" "$DESTINATION_FILE"
				done
			)
			echo "Done."
		fi

    # --- THE FIX ---
    # After all the TypeScript compilation is done, also copy the metadata file.
    echo "--- [DEBUG] Copying metadata.json to output directory... ---" >&2
    cp metadata.json "$TYPESCRIPT_OUT_DIR/metadata.json"
    # --- END FIX ---
	fi

	# Compile translations, if there are any
	if (find po/ -type f | grep ".po$") &> /dev/null; then
		if command -v msgfmt &> /dev/null; then
			compile_translations
		else
			echo "WARNING: gettext isn't installed. Skipping compilation of translations..." >&2
		fi
	fi

	# Compile resources, if there are any
	if (find data/ -type f | grep ".") &> /dev/null; then
		if command -v glib-compile-resources &> /dev/null; then
			compile_resources
		else
			echo "ERROR: glib-compile-resources isn't installed. This may cause errors for the extension. Exiting..." >&2
			exit 1
		fi
	fi

	echo "Zipping files..."
	(
		rm -f "$UUID".shell-extension.zip
		cd "$JS_DIR" && zip -qr ../"$UUID".shell-extension.zip \
			. \
			../metadata.json \
			../LICENSE \
			../"$RESOURCE_TARGET"
	)
	echo "Extension package zipped."
}

function try_restarting_gnome_shell() {
	if [ "$XDG_SESSION_TYPE" = wayland ]; then
		echo "ERROR: Failed to restart GNOME Shell. You're on Wayland. Restarting GNOME Shell is not supported..." >&2
		return 1
	fi

	echo "Trying to restart GNOME Shell to apply the changes..."
	local js result
	js='if (Meta.is_wayland_compositor()) throw new Error("Wayland detected"); \
		else Meta.restart(_("Restarting…"), global.context);'
	result=$(gdbus call \
			--session \
			--dest org.gnome.Shell \
			--object-path /org/gnome/Shell \
			--method org.gnome.Shell.Eval string:"$js")

	if echo "$result" | grep -q "true"; then
		echo "SUCCESS: Restart initiated."
	elif echo "$result" | grep -q "Wayland detected"; then
		echo "ERROR: Failed to restart GNOME Shell. You're on Wayland..." >&2
	elif echo "$result" | grep -q "false"; then
		echo "ERROR: Failed to restart GNOME Shell. Unsafe mode may be disabled." >&2
	fi
	return 0
}

function install_extension_package() {
	echo "Installing the extension..."
	gnome-extensions install --force "$UUID".shell-extension.zip
	echo "Extension installed."
	if [ "$1" = "-r" ]; then
		try_restarting_gnome_shell
	else
		echo "Log out and log back in to apply the changes."
	fi
}

function usage() {
	cat <<-EOF
	Build the zip package for this extension

	Usage:
	  $(basename "$0") [OPTION]

	Options:
	  -i, --install         Install the extension after building
	  -r, --unsafe-reload   Build and install the extension, then reload GNOME
	                        Shell. This is for development purposes as it restarts
	                        GNOME Shell with an X11 session by relying on the eval
	                        method. To use the eval method, you need to enable
	                        GNOME's unsafe mode.
	  -h, --help            Display this help message
	EOF
}


###########################
# Main script starts here #
###########################

echo "--- [DEBUG] BUILD.SH SCRIPT STARTED ---" >&2
echo "--- [DEBUG] Initial arguments: '$@'" >&2

# --- FINAL, ROBUST ARGUMENT PARSING LOGIC ---
OUT_DIR_ARG=""
SRC_DIR_ARG=""
ACTION="build"

while [ "$#" -gt 0 ]; do
    case "$1" in
        -i|--install) ACTION="install"; shift ;;
        -r|--unsafe-reload) ACTION="reload"; shift ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            if [ -z "$OUT_DIR_ARG" ]; then
                OUT_DIR_ARG="$1"
            elif [ -z "$SRC_DIR_ARG" ]; then
                SRC_DIR_ARG="$1"
            fi
            shift
            ;;
    esac
done
echo "--- [DEBUG] After parsing: ACTION='$ACTION', OUT_DIR_ARG='$OUT_DIR_ARG', SRC_DIR_ARG='$SRC_DIR_ARG' ---" >&2

# --- SETUP CWD AND OUTPUT DIRECTORY ---
if [ -n "$SRC_DIR_ARG" ]; then
    echo "--- [DEBUG] Meson source dir provided. Changing CWD to: '$SRC_DIR_ARG' ---" >&2
    cd "$SRC_DIR_ARG"
else
    echo "--- [DEBUG] No source dir from Meson. Defaulting CWD relative to script location. ---" >&2
    cd -- "$( dirname "$0" )/../"
fi
echo "--- [DEBUG] Current working directory is now: '$(pwd)' ---" >&2

UUID=$(grep -oP '"uuid": "\K[^"]+' metadata.json)
RESOURCE_XML="$UUID.gresource.xml"
RESOURCE_TARGET="$UUID.gresource"
USING_TYPESCRIPT=$(find . -maxdepth 1 -type f | grep -q "tsconfig.json" && echo "true" || echo "false")

if [ -n "$OUT_DIR_ARG" ]; then
    TYPESCRIPT_OUT_DIR="$OUT_DIR_ARG"
else
    TYPESCRIPT_OUT_DIR="dist"
fi
echo "--- [DEBUG] Final TYPESCRIPT_OUT_DIR is: '$TYPESCRIPT_OUT_DIR' ---" >&2

if [ "$USING_TYPESCRIPT" = "true" ]; then
	JS_DIR="$TYPESCRIPT_OUT_DIR"
else
	JS_DIR="src"
fi

# --- EXECUTE THE DETERMINED ACTION ---
echo "--- [DEBUG] Executing action: '$ACTION' ---" >&2
case "$ACTION" in
    build)
        build_extension_package
        ;;
    install)
        build_extension_package
        install_extension_package
        ;;
    reload)
        build_extension_package
        install_extension_package -r
        ;;
esac

echo "--- [DEBUG] BUILD.SH SCRIPT FINISHED ---" >&2
exit 0
