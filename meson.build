# podium/meson.build
project('podium',
          version: '0.1.0',
    meson_version: '>= 0.62.0',
  default_options: [ 'warning_level=2', 'werror=false', ],
)

i18n = import('i18n')
gnome = import('gnome')
python3 = find_program('python3', required: true)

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

# Install GNOME Shell Extension
extension_uuid = 'b0623e21-ee4b-408b-bcde-5d22e16c0a3b'
gnome_shell_extension_dir = join_paths(get_option('datadir'), 'gnome-shell', 'extensions', extension_uuid)

install_data(
  [
    'extension/src/extension.ts',
    'extension/metadata.json'
  ],
  install_dir: gnome_shell_extension_dir,
  rename: ['extension.js', 'metadata.json']
)

# Post-install scripts for desktop integration
gnome.post_install(
     glib_compile_schemas: true,
    gtk_update_icon_cache: true,
  update_desktop_database: true,
)
