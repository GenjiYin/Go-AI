import sys
import copy
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QMessageBox, QFrame,
                             QTextEdit, QSizePolicy)
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QRadialGradient, QFont
from PyQt6.QtCore import Qt, pyqtSignal, QPointF

from ai_tutor import AIWorker

# 围棋常量
BOARD_SIZE = 19
EMPTY, BLACK, WHITE = 0, 1, 2

class GoBoard(QWidget):
    # 定义一个信号，当状态更新时通知主窗口刷新UI
    state_updated = pyqtSignal(int, int)
    # 落子成功后通知AI分析，携带棋盘状态和历史
    move_made = pyqtSignal(list, list, int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(400, 400)
        self._margin = 30
        self._grid_size = 30
        self.init_board()

    def _update_metrics(self):
        side = min(self.width(), self.height())
        self._margin = max(20, side // 20)
        self._grid_size = (side - self._margin * 2) // (BOARD_SIZE - 1)
        board_px = self._margin * 2 + (BOARD_SIZE - 1) * self._grid_size
        self._ox = (self.width()  - board_px) // 2
        self._oy = (self.height() - board_px) // 2

    def init_board(self):
        self.board = [[EMPTY for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]
        self.current_player = BLACK
        self.move_history = []
        self.update()
        self.state_updated.emit(self.current_player, len(self.move_history))

    def paintEvent(self, event):
        self._update_metrics()
        m = self._margin
        g = self._grid_size
        ox = self._ox
        oy = self._oy

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 用 translate 把整个坐标系平移到棋盘中心，后续所有绘制不用手动加偏移
        painter.translate(ox, oy)

        # 1. 画棋盘背景色 (榧木色)，只填棋盘区域
        board_end = m + (BOARD_SIZE - 1) * g
        painter.fillRect(m - g//2, m - g//2,
                         BOARD_SIZE * g, BOARD_SIZE * g,
                         QColor("#DCB35C"))

        # 2. 画网格线
        pen = QPen(QColor("#000000"), 1.2)
        painter.setPen(pen)
        for i in range(BOARD_SIZE):
            pos = m + i * g
            painter.drawLine(m, pos, board_end, pos)
            painter.drawLine(pos, m, pos, board_end)

        # 3. 画星位
        painter.setBrush(QBrush(QColor("#000000")))
        stars = [3, 9, 15]
        for i in stars:
            for j in stars:
                center = QPointF(m + i * g, m + j * g)
                painter.drawEllipse(center, 3.5, 3.5)

        # 4. 画棋子
        for x in range(BOARD_SIZE):
            for y in range(BOARD_SIZE):
                if self.board[x][y] != EMPTY:
                    self.draw_stone(painter, x, y, self.board[x][y], m, g)

        # 5. 画坐标数字（上方和左边，1~19）
        painter.setPen(QPen(QColor("#5a3e1b")))
        font_size = max(6, g // 5)
        painter.setFont(QFont("Arial", font_size))
        for i in range(BOARD_SIZE):
            pos = m + i * g
            painter.drawText(pos - font_size, m - 4, str(i + 1))
            painter.drawText(4, pos + font_size // 2, str(i + 1))

        # 6. 画最后一步标记 (红点)
        if self.move_history:
            last_move = self.move_history[-1]
            if last_move['x'] != -1:
                painter.setBrush(QBrush(QColor("red")))
                painter.setPen(Qt.PenStyle.NoPen)
                center = QPointF(m + last_move['x'] * g, m + last_move['y'] * g)
                painter.drawEllipse(center, 3, 3)

    def draw_stone(self, painter, x, y, color, m, g):
        px = m + x * g
        py = m + y * g
        radius = g / 2 - 1.5

        gradient = QRadialGradient(px - radius/3, py - radius/3, radius)
        if color == BLACK:
            gradient.setColorAt(0, QColor("#555555"))
            gradient.setColorAt(1, QColor("#000000"))
        else:
            gradient.setColorAt(0, QColor("#FFFFFF"))
            gradient.setColorAt(1, QColor("#DDDDDD"))

        painter.setBrush(QBrush(gradient))
        
        if color == WHITE:
            painter.setPen(QPen(QColor("#CCCCCC"), 1))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            
        painter.drawEllipse(QPointF(px, py), radius, radius)

    def mousePressEvent(self, event):
        m = self._margin
        g = self._grid_size
        x = round((event.position().x() - self._ox - m) / g)
        y = round((event.position().y() - self._oy - m) / g)

        if 0 <= x < BOARD_SIZE and 0 <= y < BOARD_SIZE:
            self.play_move(x, y)

    def play_move(self, x, y):
        if self.board[x][y] != EMPTY:
            return

        new_board = copy.deepcopy(self.board)
        new_board[x][y] = self.current_player

        opponent = WHITE if self.current_player == BLACK else BLACK
        captured_any = False

        dirs = [(0, 1), (1, 0), (0, -1), (-1, 0)]
        for dx, dy in dirs:
            nx, ny = x + dx, y + dy
            if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE and new_board[nx][ny] == opponent:
                stones, liberties = self.get_group(nx, ny, new_board)
                if liberties == 0:
                    for sx, sy in stones:
                        new_board[sx][sy] = EMPTY
                    captured_any = True

        my_stones, my_liberties = self.get_group(x, y, new_board)
        if my_liberties == 0 and not captured_any:
            print("禁入点 (自杀行为)")
            return

        self.move_history.append({
            'board': copy.deepcopy(self.board),
            'player': self.current_player,
            'x': x, 'y': y
        })
        self.board = new_board
        self.current_player = opponent
        
        self.update()
        self.state_updated.emit(self.current_player, len(self.move_history))
        self.move_made.emit(
            [row[:] for row in self.board],
            list(self.move_history),
            self.current_player
        )

    def get_group(self, start_x, start_y, check_board):
        color = check_board[start_x][start_y]
        stones = []
        liberties = set()
        visited = [[False]*BOARD_SIZE for _ in range(BOARD_SIZE)]
        
        queue = [(start_x, start_y)]
        visited[start_x][start_y] = True

        while queue:
            cx, cy = queue.pop(0)
            stones.append((cx, cy))

            for dx, dy in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < BOARD_SIZE and 0 <= ny < BOARD_SIZE:
                    if check_board[nx][ny] == EMPTY:
                        liberties.add((nx, ny))
                    elif check_board[nx][ny] == color and not visited[nx][ny]:
                        visited[nx][ny] = True
                        queue.append((nx, ny))
                        
        return stones, len(liberties)

    def undo(self):
        if not self.move_history:
            return
        last_state = self.move_history.pop()
        self.board = copy.deepcopy(last_state['board'])
        self.current_player = last_state['player']
        self.update()
        self.state_updated.emit(self.current_player, len(self.move_history))

    def pass_turn(self):
        self.move_history.append({
            'board': copy.deepcopy(self.board),
            'player': self.current_player,
            'x': -1, 'y': -1
        })
        self.current_player = WHITE if self.current_player == BLACK else BLACK
        self.update()
        self.state_updated.emit(self.current_player, len(self.move_history))
        self.move_made.emit(
            [row[:] for row in self.board],
            list(self.move_history),
            self.current_player
        )


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("自学围棋 - Python桌面版")
        
        # 【修改点 1】：在最外层全局强制文本为深灰色，防止系统深色模式干扰
        self.setStyleSheet("""
            QMainWindow { background-color: #f4ede4; }
            QLabel { color: #333333; }
        """)

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QHBoxLayout(main_widget)
        layout.setContentsMargins(20, 20, 20, 20)

        # 添加棋盘
        self.board_widget = GoBoard()
        self.board_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        board_container = QFrame()
        board_container.setStyleSheet("background-color: #DCB35C; border-radius: 8px; border: 2px solid #b89142;")
        board_layout = QVBoxLayout(board_container)
        board_layout.setContentsMargins(0, 0, 0, 0)
        board_layout.addWidget(self.board_widget)
        layout.addWidget(board_container, stretch=1)

        # 添加右侧控制面板
        panel = QWidget()
        panel.setFixedWidth(300)
        
        panel.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 8px;
            }
            QPushButton {
                background-color: white;
                color: #333333;
                border: 1px solid #ccc;
                padding: 10px;
                border-radius: 5px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #f0f0f0;
            }
            QTextEdit {
                background-color: #fafafa;
                color: #333333;
                border: 1px solid #eee;
                border-radius: 5px;
                font-size: 13px;
                padding: 6px;
            }
        """)
        panel_layout = QVBoxLayout(panel)

        # 标题
        title = QLabel("围棋打谱本")
        title.setFont(QFont("Microsoft YaHei", 18, QFont.Weight.Bold))
        panel_layout.addWidget(title)

        subtitle = QLabel("AI师父指导版")
        subtitle.setStyleSheet("color: #888888; margin-bottom: 20px;")
        panel_layout.addWidget(subtitle)

        # 状态显示区
        self.turn_label = QLabel("当前落子: 黑棋")
        self.turn_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        self.turn_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # 【修改点 3】：强制这里的文字颜色
        self.turn_label.setStyleSheet("background: #f8f9fa; padding: 10px; border: 1px solid #eee; border-radius: 5px; color: #333333;")
        panel_layout.addWidget(self.turn_label)

        self.moves_label = QLabel("手数: 0")
        self.moves_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel_layout.addWidget(self.moves_label)
        
        panel_layout.addSpacing(20)

        # 师父建议区域
        tutor_header = QWidget()
        tutor_header_layout = QHBoxLayout(tutor_header)
        tutor_header_layout.setContentsMargins(0, 0, 0, 0)

        tutor_title = QLabel("师父说")
        tutor_title.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        tutor_title.setStyleSheet("color: #333333;")
        tutor_header_layout.addWidget(tutor_title)

        tutor_header_layout.addStretch()

        self.ai_toggle_btn = QPushButton("已开启")
        self.ai_toggle_btn.setCheckable(True)
        self.ai_toggle_btn.setChecked(True)
        self.ai_toggle_btn.setFixedWidth(70)
        self.ai_toggle_btn.setStyleSheet("""
            QPushButton { background-color: #27ae60; color: white; border: none;
                          border-radius: 4px; padding: 4px; font-size: 12px; }
            QPushButton:checked { background-color: #27ae60; }
            QPushButton:!checked { background-color: #aaaaaa; }
        """)
        self.ai_toggle_btn.clicked.connect(self.toggle_ai)
        tutor_header_layout.addWidget(self.ai_toggle_btn)

        panel_layout.addWidget(tutor_header)

        self.ai_status_label = QLabel("等待落子…")
        self.ai_status_label.setStyleSheet("color: #888888; font-size: 12px;")
        panel_layout.addWidget(self.ai_status_label)

        self.ai_text = QTextEdit()
        self.ai_text.setReadOnly(True)
        self.ai_text.setPlaceholderText("落子后师父将在此给出建议…")
        self.ai_text.setMinimumHeight(200)
        panel_layout.addWidget(self.ai_text)

        panel_layout.addSpacing(10)

        # 按钮
        btn_pass = QPushButton("停一手 (Pass)")
        btn_pass.clicked.connect(self.board_widget.pass_turn)
        panel_layout.addWidget(btn_pass)

        btn_undo = QPushButton("⏪ 悔棋 (Undo)")
        btn_undo.clicked.connect(self.board_widget.undo)
        panel_layout.addWidget(btn_undo)

        panel_layout.addStretch()

        # 【修改点 4】：因为这是深蓝色背景，所以这里的文字要保留为白色 (color: white;)
        btn_reset = QPushButton("重新开始")
        btn_reset.setStyleSheet("background-color: #2c3e50; color: white; border: none;")
        btn_reset.clicked.connect(self.reset_game)
        panel_layout.addWidget(btn_reset)

        layout.addWidget(panel)
        self.board_widget.state_updated.connect(self.update_ui)
        self.board_widget.move_made.connect(self.request_ai_advice)
        self._ai_worker = None
        self._ai_enabled = True

    def toggle_ai(self):
        self._ai_enabled = self.ai_toggle_btn.isChecked()
        if self._ai_enabled:
            self.ai_toggle_btn.setText("已开启")
            self.ai_status_label.setText("等待落子…")
        else:
            self.ai_toggle_btn.setText("已关闭")
            self.ai_status_label.setText("AI已关闭")
            self.ai_text.clear()

    def update_ui(self, current_player, moves_count):
        turn_text = "黑棋 (Black)" if current_player == BLACK else "白棋 (White)"
        self.turn_label.setText(f"当前落子: {turn_text}")
        self.moves_label.setText(f"手数: {moves_count}")

    def request_ai_advice(self, board, move_history, current_player):
        if not self._ai_enabled:
            return
        # 如果上一个请求还没结束，先放弃它
        if self._ai_worker and self._ai_worker.isRunning():
            self._ai_worker.result_ready.disconnect()
            self._ai_worker.error_occurred.disconnect()

        self.ai_status_label.setText("师父思考中…")
        self.ai_text.setPlaceholderText("")

        self._ai_worker = AIWorker(board, move_history, current_player)
        self._ai_worker.result_ready.connect(self.on_ai_result)
        self._ai_worker.error_occurred.connect(self.on_ai_error)
        self._ai_worker.start()

    def on_ai_result(self, text):
        self.ai_status_label.setText("建议已就绪")
        self.ai_text.setPlainText(text)

    def on_ai_error(self, error_msg):
        self.ai_status_label.setText("请求失败")
        self.ai_text.setPlainText(error_msg)

    def reset_game(self):
        reply = QMessageBox.question(self, '重新开始', '确定要清空棋盘吗？',
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.board_widget.init_board()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
