#!/usr/bin/env python3
"""
G4SimGUI — Geant4 Simulation Builder
=====================================
Launch with:  python3 main.py
"""
import sys
import os

# Allow imports from project root
sys.path.insert(0, os.path.dirname(__file__))

from PyQt5.QtWidgets import QApplication, QSplashScreen, QLabel
from PyQt5.QtCore    import Qt, QTimer
from PyQt5.QtGui     import QFont, QColor

from src.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("G4SimGUI")
    app.setApplicationVersion("1.0")
    app.setOrganizationName("Physics Simulation Tools")

    # Brief splash
    splash = QSplashScreen()
    splash.setFixedSize(480, 180)
    splash.setStyleSheet("""
        background: #1a1a2e;
        border: 2px solid #1565C0;
        border-radius: 8px;
    """)
    from PyQt5.QtWidgets import QVBoxLayout
    lay = QVBoxLayout(splash)
    t1 = QLabel("G4SimGUI")
    t1.setAlignment(Qt.AlignCenter)
    t1.setStyleSheet("color:#1565C0; font-size:36px; font-weight:bold; font-family:Arial;")
    t2 = QLabel("Geant4 Simulation Builder")
    t2.setAlignment(Qt.AlignCenter)
    t2.setStyleSheet("color:#aaa; font-size:16px; font-family:Arial;")
    t3 = QLabel("Loading…")
    t3.setAlignment(Qt.AlignCenter)
    t3.setStyleSheet("color:#666; font-size:12px; font-family:Arial;")
    lay.addWidget(t1); lay.addWidget(t2); lay.addWidget(t3)
    splash.show()
    app.processEvents()

    win = MainWindow()

    def show_main():
        splash.finish(win)
        win.show()

    QTimer.singleShot(1200, show_main)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
