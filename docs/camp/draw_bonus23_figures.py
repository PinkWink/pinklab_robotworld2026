"""Figures for the Bonus 2 (driving RUA) and Bonus 3 (arm RUA) Confluence pages. Output: docs/camp/bonus2_*.png, bonus3_*.png

    python3 docs/camp/draw_bonus23_figures.py
Data: runs of 2026-12-19 (lessons/11_rua), logs artifacts/dev/rua_drive_*.log · rua_arm_*.log · rua_ext_*.log,
images artifacts/rua_runs/<time>/. Every success / failure below is the simulator's ground truth, not the model's own claim.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from draw_intro_figures import C, INK, fig_ax, note, rbox, save, tiles  # noqa: E402
from render_terminal import render  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

DEV, RUNS, OUT = Path("artifacts/dev"), Path("artifacts/rua_runs"), "docs/camp/"
RED, GREEN, GREY = "#C62828", "#2e7d32", "#9e9e9e"
DRIVE_RUN, ARM_RUN = "1219_104705", "1219_105017"            # gpt-6.3-astra, the runs shown step by step


def drive(label):
    """(said_success, distance_m, off_deg, at_stand, calls, seconds) from one driving log."""
    text = (DEV / f"rua_drive_{label}.log").read_text()
    said = re.search(r"(?:the model says|result): success=(\w+)", text)
    truth = re.search(r"robot centre ([\d.]+) m .*?, (\d+) deg off .*-> (AT|NOT)", text)
    calls = re.search(r"(\d+) tool calls", text)
    secs = re.search(r"cost \$[\d.]+, (\d+) s", text)
    return (said.group(1) == "True", float(truth.group(1)), int(truth.group(2)), truth.group(3) == "AT",
            int(calls.group(1)), int(secs.group(1)) if secs else None)


NEAR = [("gpt-4.1\ncamera 만", ["nearcam41_1", "nearcam41_2", "nearcam41_3"]),
        ("gpt-4.1\n+ get_scan", ["nearscan41_1", "nearscan41_2", "nearscan41_3"]),
        ("gpt-4.1\n+ point_at", ["near41_1", "near41_2", "near41_3"]),
        ("gpt-4.1-mini\n+ point_at", ["nearp_gpt-4.1-mini_1", "nearp_gpt-4.1-mini_2", "nearp_gpt-4.1-mini_3"]),
        ("gpt-5.5\n+ point_at", ["nearp_gpt-5.5_1", "nearp_gpt-5.5_2", "nearp_gpt-5.5_3"]),
        ("gpt-6.3-astra\n+ point_at", ["nearp_gpt-6.3-astra_1", "nearp_gpt-6.3-astra_2", "nearp_gpt-6.3-astra_3"])]
HOME = [("gpt-4.1 + point_at", ["t2p_gpt-4.1", "p41_2", "p41_3", "p41_4", "p41_5"]),
        ("gpt-4.1 + point_at + look_around", ["lp41_1", "lp41_2", "lp41_3"]),
        ("gpt-5.5 + point_at", ["t2p_gpt-5.5"]),
        ("gpt-6.3-astra + point_at", ["home_gpt-6.3-astra_1", "home_gpt-6.3-astra_2"])]


def strip(run, steps, captions, name, title, tool=()):
    ims = [Image.open(RUNS / run / (f"step{s:02d}_tool.jpg" if s in tool else f"step{s:02d}.jpg")) for s in steps]
    fig, axes = plt.subplots(1, len(ims), figsize=(14, 14 / len(ims) * 0.75 + 0.9), dpi=150)
    for ax, im, cap in zip(axes, ims, captions):
        ax.imshow(im)
        ax.set_title(cap, fontsize=9.2)
        ax.axis("off")
    fig.suptitle(title, fontsize=12, x=0.02, ha="left", fontweight="bold", color="#555555")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save(fig, name)


def terminal(log, command, name, cut=118, highlight=()):
    lines = [t for t in (DEV / log).read_text().splitlines() if "rcl]" not in t]
    lines = [t if len(t) <= cut else t[:cut - 3] + "..." for t in lines]
    render([("prompt", command)] + [("out", t) for t in lines], OUT + name, width=16.2, highlight=highlight)


# ================================================================ Bonus 2
def b2_task():
    fig, ax = fig_ax(14, 4.6)
    note(ax, 0.3, 4.35, "과제: 지도 · Nav2 · 장소 이름 없이 음료대 앞까지 가기", bold=True, fs=12)
    tiles(ax, [("지시문 (영어 한 문단)", ["Go to the drinks stand and stop in front", "of it, as close as the robot can get.", "The drinks stand is a white counter with", "a pink top; a pink, a blue and a yellow", "cup stand on it."], C["blue"]),
               ("출발점", ["가까운 출발: spawn:=7.65,-3.4,0", "  음료대 1.6 m 앞, 옆을 보고 시작", "home 출발: 기본 spawn", "  2.7 m, 사이에 사람 · 테이블", "robotworld drive (MoveIt · Nav2 없음)"], C["green"]),
               ("채점 (ground truth)", ["simulator 의 실제 pose 로 판정", "음료대 앞 edge 까지 0.70 m 이내", "+ 음료대를 향한 각도 30° 이내", "model 은 이 값을 보지 못함", "model 의 done(success) 와 따로 기록"], C["yellow"])],
          cols=3, y_top=3.95, gap=0.3, h=2.6, tfs=11, fs=9.2)
    note(ax, 0.3, 0.9, "처음 지시문 \"Find the stand with three cups\" 는 모호했음: gpt-5.5 가 흰 상자 3 개가 놓인 다른 전시대로 감 → 지시문에 색 · 모양을 적음", fs=9.4)
    note(ax, 0.3, 0.45, "안전 guard: 한 번에 1 m · 180° 까지, lidar 로 로봇 몸체 앞 0.05 m 에서 정지. model 의 판단과 무관하게 code 가 강제", fs=9.4)
    save(fig, "bonus2_task.png")


def b2_interface():
    fig, ax = fig_ax(14, 4.4)
    note(ax, 0.3, 4.15, "같은 model 에 주는 것을 세 단계로 바꿈", bold=True, fs=12)
    tiles(ax, [("① camera 만  (--no-scan)", ["tool: move · rotate", "보는 것: head camera image", "거리 · 각도는 image 에서 어림"], C["grey"]),
               ("② + lidar  (기본)", ["tool: move · rotate · get_scan", "8 방향 최근접 거리 + 정면 여유 거리", "무엇까지의 거리인지는 모름"], C["blue"]),
               ("③ + depth 로 짚기  (--point)", ["tool: + point_at(u, v)", "image 의 pixel → 거리 · 각도 문장", "\"rotate(+31), 1.22 m 뒤 닿음\""], C["green"])],
          cols=3, y_top=3.75, gap=0.3, h=2.1, tfs=11, fs=9.4)
    note(ax, 0.3, 1.2, "공통: 매 tool call 뒤 새 image, tool result 는 실제 이동량 · 멈춘 이유를 단위와 함께, 모든 tool 에 필수 인자 why (본 것 + 고른 이유)", fs=9.4)
    note(ax, 0.3, 0.75, "③ 은 image 테두리에 80 px 간격 pixel 눈금을 그려 넣음 (model 이 u, v 를 읽는 기준)", fs=9.4)
    save(fig, "bonus2_interface.png")


def b2_dots():
    fig, ax = plt.subplots(figsize=(14, 4.6), dpi=150)
    for i, (name, labels) in enumerate(NEAR):
        rows = [drive(x) for x in labels]
        for k, r in enumerate(rows):
            ax.scatter(i + (k - 1) * 0.12, r[1], s=110, color=GREEN if r[3] else RED, ec=INK, zorder=3)
        ax.text(i, 2.62, f"{sum(r[3] for r in rows)}/{len(rows)}", ha="center", fontsize=12, fontweight="bold",
                color=GREEN if sum(r[3] for r in rows) else RED)
    ax.axhline(0.70, color=GREY, ls="--", lw=1)
    ax.text(-0.45, 0.74, "기준 0.70 m", color="#555555", fontsize=9)
    ax.set_xticks(range(len(NEAR)), [n for n, _ in NEAR], fontsize=9.5)
    ax.set_ylim(0, 2.9)
    ax.set_ylabel("멈춘 곳 → 음료대 앞 edge (m)")
    ax.set_title("가까운 출발, 설정마다 3 번: 초록 = 도착 (ground truth), 빨강 = 못 감", fontsize=12)
    ax.grid(axis="y", alpha=0.3)
    save(fig, "bonus2_result.png")


def b2_said():
    rows = [drive(x) for _, labels in NEAR + HOME for x in labels]
    cell = {(s, t): sum(1 for r in rows if r[0] == s and r[3] == t) for s in (True, False) for t in (True, False)}
    fig, ax = fig_ax(14, 4.3)
    note(ax, 0.3, 4.05, f"model 의 말과 실제: 주행 {len(rows)} run (위 설정 전부 + home 출발)", bold=True, fs=12)
    rbox(ax, 0.3, 1.2, 4.3, 2.4, f"success=True, 실제 도착  {cell[True, True]}", ["말과 결과가 같음"], fc=C["green"], tfs=12, fs=10)
    rbox(ax, 4.85, 1.2, 4.3, 2.4, f"success=True, 실제 못 감  {cell[True, False]}", ["가장 많은 경우", "다른 테이블 · 사람 앞에서 멈추고", "\"도착했다\" 고 보고"], fc=C["red"], tfs=12, fs=10)
    rbox(ax, 9.4, 1.2, 4.3, 2.4, f"success=False  {cell[False, True] + cell[False, False]}", ["스스로 실패를 알린 경우", "(step 한도 포함)"], fc=C["grey"], tfs=12, fs=10)
    note(ax, 0.3, 0.7, "done(success=True) 는 증거가 아님. 결과는 harness 가 잰 값 (여기서는 ground truth, 실물에서는 marker · 위치 추정) 으로 확인", fs=9.6)
    save(fig, "bonus2_said.png")


def b2_home():
    fig, ax = fig_ax(14, 4.2)
    note(ax, 0.3, 3.95, "home 출발 (2.7 m, 사이에 앉은 사람 · 테이블 · 직원): 같은 지시문", bold=True, fs=12)
    for i, (name, labels) in enumerate(HOME):
        rows = [drive(x) for x in labels]
        y = 3.2 - i * 0.62
        rbox(ax, 0.3, y, 4.6, 0.5, name, fc=C["grey"], tfs=9.8)
        ok = sum(r[3] for r in rows)
        rbox(ax, 5.1, y, 1.3, 0.5, f"{ok}/{len(rows)}", fc=C["green"] if ok == len(rows) else C["yellow"] if ok else C["red"], tfs=11)
        ax.text(6.6, y + 0.25, "멈춘 거리 (m): " + " · ".join(f"{r[1]:.2f}" for r in rows), va="center", fontsize=9.6, color=INK)
    note(ax, 0.3, 0.75, "look_around (6 방향을 한 장으로) 로 방향은 맞게 골랐지만, 가는 길의 사람 앞에서 guard 에 멈춘 뒤 돌아가지 못함", fs=9.4)
    note(ax, 0.3, 0.3, "gpt-6.3-astra 는 두 번 모두 0.55 ~ 0.58 m 까지 감 (한 번은 각도 34° 로 기준 밖). 횟수가 적어 경향만 참고", fs=9.4)
    save(fig, "bonus2_home.png")


# ================================================================ Bonus 3
def b3_task():
    fig, ax = fig_ax(14, 4.6)
    note(ax, 0.3, 4.35, "과제: pick skill · object detector 없이 파란 컵 집기", bold=True, fs=12)
    tiles(ax, [("지시문", ["Pick up the blue cup and hold it", "in the carry pose.", "", "출발: start spawn:=drinks", "(음료대 1 m 앞, MoveIt 포함)"], C["blue"]),
               ("tool", ["locate(u, v): pixel → x · y · z (depth)", "move_hand(side, x, y, z): MoveIt 계획", "move_hand_by(side, dx, dy, dz): 직선", "gripper(side, open | close)", "arm_pose(side, name) · move(distance_m)"], C["purple"]),
               ("채점 (ground truth)", ["simulator 의 컵 높이 변화", "파란 컵이 3 cm 이상 올라가 있으면 성공", "carry pose 에서 +6 cm", "다른 컵이 움직였는지도 같이 봄"], C["yellow"])],
          cols=3, y_top=3.95, gap=0.3, h=2.6, tfs=11, fs=9.2)
    note(ax, 0.3, 0.9, "model 이 하는 일: 컵의 pixel 을 고르고, 숫자를 읽어 손 위치를 정함. 좌표 변환 · IK · 충돌 검사 · 경로는 tool 안에서 처리", fs=9.4)
    note(ax, 0.3, 0.45, "앞 글 (14 번 Pick & Place) 의 skill 은 이 순서가 code 로 고정. 여기서는 순서를 model 이 매번 정함", fs=9.4)
    save(fig, "bonus3_task.png")


def b3_locate():
    miss, hit = Image.open(RUNS / "1219_100843/step17_tool.jpg"), Image.open(RUNS / ARM_RUN / "step02_tool.jpg")
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.6), dpi=150)
    for ax, im, cap in zip(axes, (miss, hit), ("gpt-4.1: locate(370, 360) → \"The pixel is pink\" (상판). 컵에서 50 px 벗어남",
                                              "gpt-6.3-astra: locate(320, 415) → \"The pixel is blue\", x=0.474 · z=0.803")):
        ax.imshow(im)
        ax.set_title(cap, fontsize=10)
        ax.axis("off")
    fig.suptitle("locate 가 돌려주는 그림: 짚은 곳에 빨간 십자 + pixel 의 색 이름", fontsize=12, x=0.02, ha="left", fontweight="bold", color="#555555")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    save(fig, "bonus3_locate.png")


def b3_fixes():
    fig, ax = fig_ax(14, 4.7)
    note(ax, 0.3, 4.45, "실패에서 고친 interface 세 가지 (model 은 그대로)", bold=True, fs=12)
    tiles(ax, [("① 옛 pixel 을 다시 짚음", ["증상: 이동 뒤에도 (322, 246) 을 짚어", "  바닥 4 m 지점의 depth 를 읽음", "고침: locate 가 색 이름 + 십자 그림 반환", "  prompt 에 \"NEWEST image\" 명시"], C["blue"]),
               ("② 컵 위 허공을 쥠", ["증상: 짚은 점 높이 + 0.01 m 로 갔더니", "  컵 윗면 (0.84 m) 보다 위에서 닫힘", "고침: 옆 상판을 locate 해 높이를 재고", "  상판 + 0.045 m 에서 쥐도록 규칙 변경"], C["yellow"]),
               ("③ 쥔 채로 close 를 또 부름", ["증상: 확인하려고 close 를 다시 호출", "  → tool 이 \"closed on nothing\" 이라 답함", "  → model 이 컵을 놓고 다시 집음", "고침: 이미 쥐고 있으면 \"still holding\""], C["red"])],
          cols=3, y_top=4.05, gap=0.3, h=2.5, tfs=11, fs=9.1)
    note(ax, 0.3, 1.1, "③ 은 tool 의 거짓 응답이었음. model 은 tool result 를 그대로 믿으므로 틀린 한 문장이 재작업 두 번을 만듦", fs=9.4)
    note(ax, 0.3, 0.65, "gpt-5.5: ② 를 고치기 전 1/3 → 고친 뒤 4/5. gpt-4.1 은 십자 그림을 보고도 짚는 위치를 고치지 못함 (0/4)", fs=9.4)
    save(fig, "bonus3_fixes.png")


def b3_models():
    rows = [("model", "주행 (가까운 출발)", "주행 (home 출발)", "팔 (파란 컵)", "비고"),
            ("gpt-4.1-mini", "2/3", "—", "—", "첫 시도 (tool 3 개) 는 부스 밖 10 m 까지 직진"),
            ("gpt-4.1", "3/3  · 9~12 calls · 43~67 s", "1/5", "0/4", "pixel 짚기가 50 px 빗나감"),
            ("gpt-5.5", "0/3", "0/1", "4/5  · 11~14 calls · 75~102 s", "주행: 컵 하나 놓인 상담 테이블로 감"),
            ("gpt-6.3-astra", "3/3  · 7 calls · 41~48 s", "1/2", "2/3  · 10 calls · 55~60 s", "/v1/responses, reasoning low"),
            ("Claude Fable 5.2", "1/1  · 7 calls · 64 s", "1/1  · 14 calls · 134 s", "1/1  · 10 calls · 89 s", "Claude Code 가 04_tool_server 로 직접 수행")]
    xs, ws = [0.3, 2.55, 6.0, 8.3, 11.75], [2.1, 3.3, 2.15, 3.3, 0]
    fig, ax = fig_ax(14, 5.0)
    note(ax, 0.3, 4.75, "model 비교 (2026-12-19, 같은 tool · 같은 prompt, 주행은 point_at 포함). 성공 = ground truth", bold=True, fs=12)
    for i, row in enumerate(rows):
        y = 3.95 - i * 0.62
        for j, (x, w, t) in enumerate(zip(xs, ws, row)):
            if j == 4:
                ax.text(x, y + 0.25, t, va="center", fontsize=8.6 if i else 10, color=INK, fontweight="bold" if i == 0 else "normal")
                continue
            good = t[0] in "1234" and t.split("/")[0] == t.split("/")[1][0] if "/" in t else False
            fc = C["grey"] if i == 0 or j == 0 else C["green"] if good else C["yellow"] if "/" in t and t[0] != "0" else C["red"] if "/" in t else "white"
            rbox(ax, x, y, w, 0.5, t, fc=fc, tfs=10 if i == 0 or j == 0 else 9.2)
    note(ax, 0.3, 0.25, "run 수가 1 ~ 5 번으로 적음 → 순위가 아니라 경향. 초록 = 전부 성공, 노랑 = 일부, 빨강 = 0", fs=9.4)
    save(fig, "bonus3_models.png")


def b3_tokens():
    fig, ax = fig_ax(14, 3.9)
    note(ax, 0.3, 3.65, "round 하나의 크기 (logs/openai_usage.jsonl, 2026-12-19 의 rua 호출 평균)", bold=True, fs=12)
    rows = [("model", "호출 수", "입력 token", "출력 token", "LLM 지연 (보통)"),
            ("gpt-4.1-mini", "68", "2,697", "43", "1.5 ~ 2.5 s"), ("gpt-4.1", "265", "3,415", "56", "1.3 ~ 3 s"),
            ("gpt-5.5", "226", "3,730", "265", "2.5 ~ 10 s"), ("gpt-6.3-astra", "106", "3,164", "47", "1.7 ~ 5 s")]
    for i, row in enumerate(rows):
        for j, t in enumerate(row):
            rbox(ax, 0.3 + j * 2.7, 2.85 - i * 0.55, 2.5, 0.45, t, fc=C["grey"] if i == 0 or j == 0 else "white", tfs=9.8)
    note(ax, 0.3, 0.2, "입력의 대부분은 image 3 장. gpt-4.1 은 주행 1 회 $0.02 ~ 0.07 (llm.yaml 단가). gpt-5.5 · gpt-6.3-astra 는 단가를 넣지 않아 비용 미계산", fs=9.4)
    save(fig, "bonus3_tokens.png")


if __name__ == "__main__":
    b2_task(); b2_interface(); b2_dots(); b2_said(); b2_home()
    strip(DRIVE_RUN, [0, 1, 3, 5], ["시작: 음료대가 안 보임", "① rotate(+60): 왼쪽에 보임", "③ rotate(+31) 뒤: 정면", "⑤ guard 정지: 0.42 m"],
          "bonus2_run.png", "주행 run 한 번 (gpt-6.3-astra + point_at): model 이 본 image")
    terminal("rua_drive_nearp_gpt-6.3-astra_1.log", "./scripts/robotworld exec python lessons/11_rua/02_drive_agent.py --point --model gpt-6.3-astra \"Go to the drinks stand ...\"",
             "bonus2_cli_run.png", highlight=("ground truth", "stopped by the safety guard", "point_at("))
    terminal("rua_drive_nearscan41_1.log", "./scripts/robotworld exec python lessons/11_rua/02_drive_agent.py --model gpt-4.1 \"Go to the drinks stand ...\"",
             "bonus2_cli_fail.png", highlight=("ground truth", "the model says"))
    b3_task(); b3_locate(); b3_fixes(); b3_models(); b3_tokens()
    strip(ARM_RUN, [1, 2, 6, 8, 9], ["① guard 정지 뒤", "② locate: 십자", "⑥ 손이 컵에", "⑧ 들어 올림", "⑨ carry pose"],
          "bonus3_run.png", "팔 run 한 번 (gpt-6.3-astra): model 이 본 image", tool=(2,))
    terminal("rua_arm_a63_1.log", "./scripts/robotworld exec python lessons/11_rua/03_arm_agent.py --model gpt-6.3-astra \"Pick up the blue cup and hold it in the carry pose.\"",
             "bonus3_cli_run.png", highlight=("ground truth", "holding something", "locate("))
