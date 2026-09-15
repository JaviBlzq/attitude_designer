from PySide6.QtCore import QObject, QTimer, Signal


class PlaybackController(QObject):
    time_changed = Signal(float)
    playing_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.duration_s = 0.0
        self.time_s = 0.0
        self.fps = 30
        self.speed = 1.0
        self.loop = False

    def configure(self, duration_s: float, fps: int) -> None:
        self.duration_s, self.fps = duration_s, max(1, fps)
        self.timer.setInterval(round(1000 / self.fps))
        self.set_time(min(self.time_s, duration_s))

    def play(self) -> None:
        self.timer.start()
        self.playing_changed.emit(True)

    def pause(self) -> None:
        self.timer.stop()
        self.playing_changed.emit(False)

    def stop(self) -> None:
        self.pause()
        self.set_time(0.0)

    def set_time(self, value: float) -> None:
        self.time_s = max(0.0, min(float(value), self.duration_s))
        self.time_changed.emit(self.time_s)

    def _tick(self) -> None:
        new = self.time_s + self.speed / self.fps
        if new > self.duration_s:
            if self.loop:
                new = 0.0
            else:
                self.pause()
                new = self.duration_s
        self.set_time(new)
