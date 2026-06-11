import os
from openai import OpenAI
from PyQt6.QtCore import QThread, pyqtSignal

import config

SYSTEM_PROMPT = """你是一个精通围棋的存在，寄居在这个程序里陪一个初学者下棋。

你的任务：
1. 看懂当前局面，直接给出下一步落子建议，只给一个落点，不要改口
2. 坐标必须用"(列, 行)"格式，例如"(12, 5)"表示第12列第5行
3. 说清楚为什么这么下，2~4句话，重点讲清楚理由

落子合法性要求（非常重要）：
- 建议的落点必须是空位，不能是黑棋或白棋已经占据的位置
- 建议前请在【当前棋盘上的棋子】中逐一核对，确认该坐标不在黑棋列表也不在白棋列表中
- 建议的落点不能在【禁入点】列表中

说话要求：
- 直接说建议落点和原因，不要吐槽，不要评价对方下得好不好
- 口语化，自然，不要像在写教材
- 专业术语用了就顺口解释一下，别让人听不懂

棋盘方位参考（19路）：
- 天元是 (10, 10)，棋盘正中心
- 四个角的星位分别是：(4, 4)、(16, 4)、(4, 16)、(16, 16)
- 列从左到右为 1～19，行从上到下为 1～19"""

def to_coord(x, y):
    """将棋盘坐标 (x, y)（0-based）转为"(列, 行)"格式，如 (11, 4) → (12, 5)"""
    return f"({x+1}, {y+1})"


def board_to_text(board, move_history, current_player):
    """将棋盘状态和历史手顺转换为文字描述（方案B）"""
    player_name = {1: "黑棋", 2: "白棋"}

    # 1. 完整手顺
    history_parts = []
    for i, move in enumerate(move_history):
        p = player_name[move['player']]
        if move['x'] == -1:
            history_parts.append(f"{i+1}.{p}停一手")
        else:
            history_parts.append(f"{i+1}.{p}{to_coord(move['x'], move['y'])}")

    history_text = "  ".join(history_parts) if history_parts else "（尚未落子）"

    # 2. 当前棋盘快照，黑白分开列出，更易读
    black_stones = []
    white_stones = []
    for x in range(19):
        for y in range(19):
            if board[x][y] == 1:
                black_stones.append(to_coord(x, y))
            elif board[x][y] == 2:
                white_stones.append(to_coord(x, y))

    black_text = "、".join(black_stones) if black_stones else "无"
    white_text = "、".join(white_stones) if white_stones else "无"
    board_text = f"黑棋（共{len(black_stones)}子）：{black_text}\n白棋（共{len(white_stones)}子）：{white_text}"

    # 3. 计算当前玩家的禁入点（落下去自己无气且无法提子）
    forbidden = []
    opponent = 2 if current_player == 1 else 1
    dirs = [(0,1),(1,0),(0,-1),(-1,0)]

    def get_liberties(brd, sx, sy):
        color = brd[sx][sy]
        visited = set()
        queue = [(sx, sy)]
        visited.add((sx, sy))
        liberties = set()
        while queue:
            cx, cy = queue.pop(0)
            for dx, dy in dirs:
                nx, ny = cx+dx, cy+dy
                if 0 <= nx < 19 and 0 <= ny < 19:
                    if brd[nx][ny] == 0:
                        liberties.add((nx, ny))
                    elif brd[nx][ny] == color and (nx, ny) not in visited:
                        visited.add((nx, ny))
                        queue.append((nx, ny))
        return liberties

    for x in range(19):
        for y in range(19):
            if board[x][y] != 0:
                continue
            # 模拟落子
            test = [row[:] for row in board]
            test[x][y] = current_player
            # 先检查能否提掉对方的子
            can_capture = False
            for dx, dy in dirs:
                nx, ny = x+dx, y+dy
                if 0 <= nx < 19 and 0 <= ny < 19 and test[nx][ny] == opponent:
                    if not get_liberties(test, nx, ny):
                        can_capture = True
                        break
            # 自己落下后没气且无法提子 → 禁入点
            if not can_capture and not get_liberties(test, x, y):
                forbidden.append(to_coord(x, y))

    forbidden_text = "、".join(forbidden) if forbidden else "无"

    # 3. 最后一手
    if move_history and move_history[-1]['x'] != -1:
        last = move_history[-1]
        last_text = f"{player_name[last['player']]}落在 {to_coord(last['x'], last['y'])}"
    elif move_history:
        last_text = f"{player_name[move_history[-1]['player']]}停一手"
    else:
        last_text = "（开局）"

    return f"""【坐标说明】列从左到右为 1～19，行从上到下为 1～19。(1, 1) 在左上角，(19, 19) 在右下角。

【落子手顺（共{len(move_history)}手）】
{history_text}

【当前棋盘上的棋子】
{board_text}

【{player_name[current_player]}的禁入点（不能落子）】：{forbidden_text}

【当前局面】第{len(move_history)}手刚落完，{last_text}。现在轮到{player_name[current_player]}落第{len(move_history)+1}手，请给出建议。"""


def load_study_notes():
    """读取学习内容.txt，文件不存在时返回空字符串"""
    path = os.path.join(os.path.dirname(__file__), "学习内容.txt")
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    return content


class AIWorker(QThread):
    """在后台线程调用 AI，通过信号返回结果"""
    result_ready = pyqtSignal(str)   # 成功：返回 AI 回复文本
    error_occurred = pyqtSignal(str) # 失败：返回错误信息

    def __init__(self, board, move_history, current_player):
        super().__init__()
        self.board = [row[:] for row in board]
        self.board_text = board_to_text(board, move_history, current_player)
        self.study_notes = load_study_notes()

    def run(self):
        try:
            client = OpenAI(api_key=config.API_KEY, base_url=config.BASE_URL)

            # 拼接 user message
            if self.study_notes:
                user_content = f"【我的学习档案】\n{self.study_notes}\n\n{self.board_text}"
            else:
                user_content = self.board_text

            print(f"\n{'='*40}\n[发给AI的内容]\n{user_content}\n{'='*40}\n")

            response = client.chat.completions.create(
                model=config.MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": user_content},
                ],
                max_tokens=1000,
                extra_body={"thinking": {"type": "disabled"}},
            )
            reply = response.choices[0].message.content.strip()
            reply = self._validate_reply(reply)
            print(f"[AI回复] {reply}")
            self.result_ready.emit(reply)

        except Exception as e:
            self.error_occurred.emit(f"AI请求失败：{e}")

    def _validate_reply(self, reply):
        """检查AI建议的第一个坐标是否已被占用，若是则附加警告"""
        import re
        coord_re = re.compile(r"\((\d+),\s*(\d+)\)")
        match = coord_re.search(reply)  # 只取第一个
        if match:
            col, row = int(match.group(1)), int(match.group(2))
            if 1 <= col <= 19 and 1 <= row <= 19:
                x, y = col - 1, row - 1
                if self.board[x][y] != 0:
                    occupied = "黑棋" if self.board[x][y] == 1 else "白棋"
                    reply += f"\n\n⚠️ 注意：({col}, {row}) 已被{occupied}占据，请重新判断落点。"
        return reply
