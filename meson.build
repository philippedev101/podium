# podium/meson.build
project('podium',
          version: '0.1.0',
    meson_version: '>= 0.62.0',
  default_options: [ 'warning_level=2', 'werror=false', ],
)

i18n = import('i18n')
gnome = import('gnome')
python3 = find_program('python3', required: true)

# --- SINGLE SOURCE OF TRUTH: Read UUID from metadata.json (for Meson's use) ---
# This ensures Meson uses the same UUID as the extension itself for installation paths.
uuid_extractor = files('scripts/extract_uuid.py')
metadata_path = join_paths(meson.source_root(), 'extension', 'metadata.json')
uuid_cmd = run_command(python3, uuid_extractor, metadata_path, check: true)
extension_uuid = uuid_cmd.stdout().strip()
if extension_uuid == ''
  error('Failed to extract UUID from extension/metadata.json')
endif
message('Found Extension UUID: ' + extension_uuid)
# --- END SSOT ---

# Define project-wide variables
podium_prefix = get_option('prefix')
pkgdatadir = join_paths(get_option('datadir'), 'podium')
version = meson.project_version()
application_id = 'io.github.philippedev101.Podium'
localedir = join_paths(podium_prefix, get_option('localedir'))

# Process subdirectories
subdir('data')
subdir('po')
subdir('src')

# --- DEFINITIVE BUILD SCRIPT: Build the GNOME Shell Extension ---
# The installation path now correctly uses the UUID read from the JSON file.
gnome_shell_extension_dir = join_paths(get_option('datadir'), 'gnome-shell', 'extensions', extension_uuid)

npm_prog = find_program('npm', required: true)
npx_prog = find_program('npx', required: true)

extension_src_dir = join_paths(meson.source_root(), 'extension')
js_output_dir = join_paths(meson.build_root(), 'extension', 'js')

typescript_build = custom_target(
  'compile-typescript',
  input: [
    'extension/src/extension.ts',
    'extension/src/prefs.ts',
    'extension/tsconfig.json',
    'extension/src/schemas/org.gnome.shell.extensions.podium.gschema.xml',
    'extension/src/stylesheet.css'
  ],
  output: ['js'],
  command: [find_program('extension/scripts/build.sh'), js_output_dir, extension_src_dir],
  build_by_default: true,
  env: [
    'NPM_PATH=' + npm_prog.full_path(),
    'NPX_PATH=' + npx_prog.full_path(),
  ]
)

# This block handles the final installation for packaging, not for development.
# Our development workflow uses a symlink instead.
install_data(
  ['extension/metadata.json', 'extension/src/schemas/org.gnome.shell.extensions.podium.gschema.xml'],
  install_dir: gnome_shell_extension_dir
)
# --- END of Definitive Build Script ---

# --- NEW: Create a single-file trigger for the watcher ---
# This target does nothing but depend on the main compile target.
# It's a clean "signal" that the build is complete.
run_target(
  'build-complete-trigger',
  command: ['true'], # A command that does nothing and always succeeds
  depends: typescript_build
)

# Post-install scripts for desktop integration
gnome.post_install(
     glib_compile_schemas: true,
    gtk_update_icon_cache: true,
  update_desktop_database: true,
)
