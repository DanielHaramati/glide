"""Draws the app's icon from Glide's own parachutist. Run with Glide's python from anywhere."""
import sys; from pathlib import Path; here = Path(__file__).resolve().parent; sys.path.insert(0, str(here.parent))
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QImage, QLinearGradient, QPainter
from glide import rig
app = QGuiApplication(["", "-platform", "offscreen"]); out = here / "app/src/main/res/mipmap-xxxhdpi"
im = QImage(432, 432, QImage.Format_ARGB32_Premultiplied); im.fill(0); p = QPainter(im); p.setRenderHint(QPainter.Antialiasing)
p.translate(216, 244); k = 432 / 108 * .66; p.scale(k, k); f = QLinearGradient(0, -53, 0, 40); [f.setColorAt(a, c) for a, c in ((0, rig.PINK), (.5, rig.ROSE), (1, rig.CORAL))]
rig.line_art(p, rig.Man().shape(1.06), 1.6, QBrush(f), 4.4); p.end(); im.save(str(out / "ic_front.png")); rig.app_icon(192).save(str(out / "ic_launcher.png"))
