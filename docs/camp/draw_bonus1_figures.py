"""Figures for the Bonus 1 Confluence page (RUA: Robot-Use Agent, concept). Output: docs/camp/bonus1_*.png

    python3 docs/camp/draw_bonus1_figures.py
Numbers quoted from papers are the authors' own reports (arXiv, 2026-11 ~ 12); the page lists the sources.
The PL-2M tool list is lessons/11_rua/robot_tools.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from draw_intro_figures import C, INK, arrow, chain, fig_ax, label, note, rbox, save, tiles  # noqa: E402


def what():
    fig, ax = fig_ax(14, 4.7)
    note(ax, 0.3, 4.45, "RUA (Robot-Use Agent): 범용 VLM 이 robot 을 tool 로 사용함", bold=True, fs=12)
    tiles(ax, [("computer-use agent", ["화면 screenshot 을 봄", "click · type 을 tool 로 호출", "결과 화면을 다시 봄"], C["grey"]),
               ("robot-use agent", ["camera image · sensor 요약을 봄", "move · rotate · gripper 를 tool 로 호출", "tool result 와 새 image 를 다시 봄"], C["green"]),
               ("공통점", ["model 은 robot 용으로 학습하지 않음", "할 수 있는 일 = 주어진 tool 목록", "tool 설명 문장이 곧 사용 설명서"], C["blue"])],
          cols=3, y_top=4.0, gap=0.3, h=2.2, tfs=11.5, fs=9.4)
    note(ax, 0.3, 1.3, "용어 출처: Phillip Isola, \"Robot-use agents\" (2026-09). computer-use · tool-use 와 같은 방식으로 robot 을 쓴다는 뜻", fs=9.6)
    note(ax, 0.3, 0.85, "harness = model 바깥의 나머지 전부 (loop · tool · prompt · 안전 장치). 이 track 에서 만드는 것은 harness 임", fs=9.6)
    save(fig, "bonus1_what.png")


def vla_vs_rua():
    fig, ax = fig_ax(14, 5.3)
    note(ax, 0.3, 5.05, "VLA 와 RUA: robot 을 움직이는 두 가지 방식 (이 글의 정리)", bold=True, fs=12)
    rows = [("", "VLA (Vision-Language-Action)", "RUA (Robot-Use Agent)"),
            ("model", "robot data 로 학습한 전용 policy", "범용 VLM · LLM 그대로"),
            ("출력", "joint · end-effector action (수십 Hz)", "tool call 한 개 (수 초에 한 번)"),
            ("움직임 계산", "model 이 직접 냄", "tool 안의 controller · IK · planner"),
            ("새 작업", "data 수집 + fine-tuning", "prompt · tool 수정"),
            ("강한 곳", "빠르고 접촉이 많은 동작", "긴 순서 · 상식 · 말로 바꾸는 지시"),
            ("약한 곳", "data 밖의 상황 · 긴 추론", "latency · 정밀한 동작 · 호출 비용")]
    for i, (k, a, b) in enumerate(rows):
        y = 4.3 - i * 0.62
        head = i == 0
        if not head:
            rbox(ax, 0.3, y, 2.3, 0.5, k, fc=C["grey"], tfs=10)
        rbox(ax, 2.8, y, 5.3, 0.5, a, fc=C["yellow"] if head else "white", tfs=10.5 if head else 9.6)
        rbox(ax, 8.3, y, 5.4, 0.5, b, fc=C["green"] if head else "white", tfs=10.5 if head else 9.6)
    note(ax, 0.3, 0.25, "둘은 섞어 쓸 수 있음: 학습한 policy 를 RUA 의 tool (skill) 로 넣는 연구도 있음 (Emerge-Harness, arXiv 2612.22178)", fs=9.4)
    save(fig, "bonus1_vla_vs_rua.png")


def loop():
    fig, ax = fig_ax(14, 4.3)
    note(ax, 0.3, 4.05, "RUA loop: 보고 → 생각하고 → tool 하나 → 결과", bold=True, fs=12)
    spans = chain(ax, [("observe", ["camera image", "+ sensor 요약 문장"]), ("reason", ["VLM 호출 1 번", "본 것 · 고른 이유 한 문장"]),
                       ("tool call 1 개", ["move(distance_m=0.5)", "한 round 에 하나만"]), ("실행", ["ROS 2 controller", "안전 guard 가 먼저 막음"]),
                       ("tool result", ["\"moved 0.31 m, stopped:", "obstacle 0.05 m ahead\""])],
                  y=1.5, h=1.9, tfs=10.5, fs=8.8, gap=0.3, colors=[C["blue"], C["yellow"], C["purple"], C["green"], C["grey"]])
    x_end, x_start = (spans[-1][0] + spans[-1][1]) / 2, (spans[0][0] + spans[0][1]) / 2
    ax.plot([x_end, x_end, x_start], [1.5, 1.0, 1.0], color=INK, lw=1.6, zorder=4)
    arrow(ax, (x_start, 1.0), (x_start, 1.5))
    label(ax, 7.0, 1.0, "새 image 와 함께 다음 round  ·  done(success, summary) 을 부르면 끝")
    note(ax, 0.3, 0.4, "model 은 좌표 · 속도 profile 을 계산하지 않음. '무엇을 얼마나' 만 정하고, 실제로 일어난 일은 tool result 문장으로 받음", fs=9.6)
    save(fig, "bonus1_loop.png")


def interface():
    fig, ax = fig_ax(14, 4.9)
    note(ax, 0.3, 4.65, "같은 model 도 interface 에 따라 결과가 달라짐 (논문 저자들이 보고한 수치)", bold=True, fs=12)
    tiles(ax, [("RUIBench (arXiv 2611.31115)", ["질문: 좋은 robot-use interface 란?", "interface 설계만 바꿔 성공률 45 % → 81 %", "simulation · frontier agent 한 종 기준", "실패하고도 success 를 선언하는 일이 잦음"], C["blue"]),
               ("JustRUA (arXiv 2611.16009)", ["GPT-6 를 쓴 통제 실험", "depth 를 주면 빈 grasp 41 → 16", "RoboDojo 점수 29.7 → 50.3", "동작 하나 = control step 20 개 (약 0.8 s)"], C["green"]),
               ("이 track 에서 조절하는 것", ["tool 이름 · 인자 단위 (m · deg)", "tool result 문장 (실제 이동량 · 멈춘 이유)", "sensor 를 주는 방식 (image · lidar 요약 · depth)", "한 번에 움직일 수 있는 양"], C["yellow"])],
          cols=3, y_top=4.2, gap=0.3, h=2.6, tfs=11, fs=9.2)
    note(ax, 0.3, 1.1, "수치는 각 논문의 자체 보고 (peer review 전 preprint). 조건이 달라 서로 비교할 수 없음", fs=9.6)
    note(ax, 0.3, 0.65, "Bonus 2 · 3 에서 lidar 를 뺀 run, depth 를 쓰는 locate tool 로 직접 확인함", fs=9.6)
    save(fig, "bonus1_interface.png")


def limits():
    fig, ax = fig_ax(14, 4.5)
    note(ax, 0.3, 4.25, "RUA 의 약점", bold=True, fs=12)
    tiles(ax, [("latency", ["round 마다 VLM 호출 1 번 (초 단위)", "움직이는 물체 · 균형 제어는 못 맡김", "→ 빠른 loop 는 tool 안의 controller 가 맡음"], C["red"]),
               ("신뢰성", ["같은 지시에도 매번 다른 순서", "실패했는데 success 로 보고하기도 함", "→ 결과는 tool 이 잰 값으로 확인"], C["yellow"]),
               ("성능", ["정밀한 동작은 전용 policy 보다 낮음", "image 만으로는 거리 판단이 어긋남", "→ depth · lidar 를 숫자로 줌"], C["purple"]),
               ("안전", ["model 은 틀린 tool call 을 낼 수 있음", "prompt 의 '조심해' 는 보장이 아님", "→ 이동량 제한 · lidar guard 를 code 로"], C["green"])],
          cols=4, y_top=3.85, gap=0.25, h=2.3, tfs=11.5, fs=8.3)
    note(ax, 0.3, 1.15, "latency · 신뢰성 · 성능은 Isola 의 글이 든 한계. 안전 항목은 이 track 의 설계 원칙 (출처 없음, 우리 결정)", fs=9.6)
    note(ax, 0.3, 0.7, "이어지는 연구: Fast-RUA (arXiv 2612.06021) · Native-RUA (arXiv 2612.28879) · Unified-RUA (arXiv 2612.16356)", fs=9.6)
    save(fig, "bonus1_limits.png")


def pl2m_tools():
    fig, ax = fig_ax(14, 6.45)
    note(ax, 0.3, 6.2, "PL-2M 의 tool 목록 (lessons/11_rua/robot_tools.py)", bold=True, fs=12)
    rows = [("get_scan()", "lidar 를 8 방향 최근접 거리 + 정면 여유 거리 문장으로", C["blue"]),
            ("move(distance_m)", "직진 · 후진. 한 번에 1.0 m 까지. lidar guard 가 장애물 앞에서 세움", C["green"]),
            ("rotate(angle_deg)", "제자리 회전. + 왼쪽 / - 오른쪽, 한 번에 180° 까지", C["green"]),
            ("point_at(u, v)", "image 의 pixel 한 점 → 거리 · 각도 (depth 사용, 주행용)", C["blue"]),
            ("locate(u, v)", "image 의 pixel 한 점 → robot 기준 x · y · z (depth 사용)", C["blue"]),
            ("move_hand(side, x, y, z)", "gripper 를 그 위치로 (MoveIt 이 IK · 경로 계산)", C["purple"]),
            ("move_hand_by(side, dx, dy, dz)", "지금 위치에서 직선으로 조금 (축마다 0.20 m 까지)", C["purple"]),
            ("gripper(side, open | close)", "열기 · 닫기. 벌어진 폭과 잡았는지를 알려 줌", C["purple"]),
            ("arm_pose(side, name)", "미리 정한 자세 (ready · transport · carry ...)", C["purple"]),
            ("done(success, summary)", "끝내기. model 이 스스로 판단해서 부름", C["grey"])]
    for i, (k, v, fc) in enumerate(rows):
        y = 5.45 - i * 0.56
        rbox(ax, 0.3, y, 4.0, 0.46, k, fc=fc, tfs=9.8)
        ax.text(4.55, y + 0.23, v, va="center", fontsize=9.8, color=INK)
    note(ax, 0.3, 0.15, "파랑 = 보기 · 초록 = 주행 (Bonus 2) · 보라 = 팔 (Bonus 3). 모든 tool 은 실제로 일어난 일을 단위와 함께 문장으로 돌려줌", fs=9.4)
    save(fig, "bonus1_pl2m_tools.png")


def vs_pipeline():
    fig, ax = fig_ax(14, 4.9)
    note(ax, 0.3, 4.65, "앞 글 (16 ~ 19 번) 의 LLM 과 무엇이 다른가", bold=True, fs=12)
    rbox(ax, 0.3, 1.1, 6.5, 3.1, "LLM → RobotPlan → Task Manager", ["LLM 호출은 처음 한 번 (문장 → 계획)", "실행은 정해진 skill: Nav2 · PickPlace",
                                                                    "장소 이름 · 지도 · marker 를 미리 준비", "LLM 은 camera 를 보지 않음", "빠르고 반복 결과가 같음",
                                                                    "준비한 장소 · 물체 밖의 일은 못 함"], fc=C["yellow"], align="left", dy=0.38, fs=9.6)
    rbox(ax, 7.2, 1.1, 6.5, 3.1, "RUA", ["VLM 호출은 round 마다 (보고 → tool 하나)", "실행은 낮은 수준 tool: move · rotate · move_hand",
                                         "지도 · 장소 이름 없이 image 와 lidar 로 찾아감", "매 round camera image 를 봄", "느리고 run 마다 순서가 다름",
                                         "준비하지 않은 지시도 시도할 수 있음"], fc=C["green"], align="left", dy=0.38, fs=9.6)
    note(ax, 0.3, 0.6, "어느 쪽이 낫다가 아님. 정해진 일은 pipeline, 정해지지 않은 일은 RUA. 같은 robot · 같은 simulator 에서 둘을 비교해 보는 것이 이 track 의 목적", fs=9.4)
    save(fig, "bonus1_vs_pipeline.png")


def track():
    fig, ax = fig_ax(14, 3.6)
    note(ax, 0.3, 3.35, "Bonus track 구성", bold=True, fs=12)
    chain(ax, [("Bonus 1  개념", ["RUA 란 · loop · interface", "(이 글)"]), ("Bonus 2  주행 RUA", ["drive mode · camera + lidar", "move · rotate 로 음료대 찾아가기"]),
               ("Bonus 3  팔 RUA", ["image 에서 컵을 짚어 집기", "+ model 비교 (GPT · Claude)"])],
          y=1.0, h=1.9, tfs=11.5, fs=9.6, gap=0.5, colors=[C["blue"], C["green"], C["purple"]])
    note(ax, 0.3, 0.5, "준비: 19 번 글까지의 설치 그대로 + OPENAI_API_KEY (.env). 추가 package 없음", fs=9.6)
    save(fig, "bonus1_track.png")


if __name__ == "__main__":
    for f in (what, vla_vs_rua, loop, interface, limits, pl2m_tools, vs_pipeline, track):
        f()
