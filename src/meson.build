# src/meson.build

pygobject_dep = dependency('pygobject-3.0', required: true)
gtk_dep = dependency('gtk4', required: true)

# --- Python Module Installation ---
# NOTE: The python source files are now installed into a subdirectory
# of pkgdatadir to act as a proper module.
python_module_dir = join_paths(pkgdatadir, 'podium')

install_data(
  [
    'core/__init__.py',
    'core/models.py',
    'core/exceptions.py',
    'core/log_config.py',
    'core/state_manager.py',
    'core/container_engine.py',
    'core/play_manager.py',
    'core/scene_manager.py',
    'core/podium_manager.py',
    'core/dbus_service.py',
    'core/config_watcher.py',
    'core/migration.py',
    'core/app_catalog.py',
    'core/py.typed',
  ],
  install_dir: join_paths(python_module_dir, 'core')
)

install_data(
  [
    'dashboard/__init__.py',
    'dashboard/__main__.py',
    'dashboard/main.py',
    'dashboard/window.py',
    'dashboard/event_bridge.py',
    'dashboard/sidebar.py',
    'dashboard/scene_detail.py',
    'dashboard/scene_config_dialog.py',
    'dashboard/all_scenes_view.py',
    'dashboard/app_catalog_dialog.py',
  ],
  install_dir: join_paths(python_module_dir, 'dashboard')
)

install_data(
  [
    'cli/__init__.py',
    'cli/__main__.py',
    'cli/main.py',
  ],
  install_dir: join_paths(python_module_dir, 'cli')
)


# --- Resource Compilation ---
podium_resources = gnome.compile_resources('podium-resources',
  'dashboard/podium.gresource.xml',
  gresource_bundle: true,
  install: true,
  install_dir: pkgdatadir
)

# --- Executable Wrapper Script Configuration ---
conf_data = configuration_data()
conf_data.set('PYTHON', python3.full_path())
conf_data.set('VERSION', version)
conf_data.set('pkgdatadir', pkgdatadir)

# --- THE FIX ---
# Pass the project's root build directory, not the current one.
# This ensures our path construction in the script is correct.
conf_data.set('builddir', meson.project_build_root())

podium_executable_target = configure_file(
  input: 'dashboard/podium.in',
  output: 'podium',
  configuration: conf_data,
  install: true,
  install_dir: get_option('bindir')
)

podium_cli_target = configure_file(
  input: 'cli/podium-cli.in',
  output: 'podium-cli',
  configuration: conf_data,
  install: true,
  install_dir: get_option('bindir')
)

# --- Development Run Target ---
# This is now simpler. It just runs the configured script.
run_target(
  'run',
  command: [podium_executable_target],
  depends: podium_resources
)
