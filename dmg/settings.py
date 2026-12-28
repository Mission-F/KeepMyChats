# Finestra del DMG: l'app a sinistra, Applicazioni a destra. Usato da release.sh con dmgbuild.
import os
here = defines["here"]
app = defines["app"]
files = [app]
symlinks = {"Applications": "/Applications"}
icon = os.path.join(app, "Contents/Resources/icon.icns")
background = os.path.join(here, "background.png")  # accanto c'è la versione @2x
format = "ULFO"
filesystem = "HFS+"
window_rect = ((200, 140), (680, 508))  # 480 di sfondo più la barra del titolo
default_view = "icon-view"
show_status_bar = show_tab_view = show_toolbar = show_pathbar = show_sidebar = False
icon_size = 128
text_size = 13
icon_locations = {os.path.basename(app): (170, 208), "Applications": (510, 208)}
