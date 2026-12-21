## 1. 팔 RUA 의 과제

### 과제 · tool · 채점

![지시문 · tool 6 개 · ground truth 채점](bonus3_task.png){width=1000}

### locate: pixel 을 3D 점으로

![짚은 곳의 십자 표시와 색 이름](bonus3_locate.png){width=1000}

## 2. 실행: lessons/11_rua

### 터미널 1: simulator

```bash
./scripts/robotworld start rviz:=false spawn:=drinks \
  camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
```

- `start`: MoveIt 포함 · `spawn:=drinks`: 음료대 1 m 앞에서 시작

### 터미널 2: 팔 agent

```bash
./scripts/robotworld exec python lessons/11_rua/03_arm_agent.py --model gpt-6.3-astra \
  "Pick up the blue cup and hold it in the carry pose."
```

### model 이 본 image

![guard 정지 → locate → 쥐기 → 들기 → carry pose](bonus3_run.png){width=1000}

### 실행 결과

![tool call 10 번, 60 s, cup_blue lifted (+6 cm)](bonus3_cli_run.png){width=1000}

## 3. 결과

### 실패에서 고친 것

![옛 pixel · grasp 높이 · 쥔 채 close](bonus3_fixes.png){width=1000}

## 4. 코드

### 짚은 곳 되돌려 주기 - 03_arm_agent.py locate 발췌

```python
# lessons/11_rua/03_arm_agent.py
def locate(robot, u, v):
    point, sentence = robot.locate(u, v)                 # depth → robot 기준 x · y · z
    image = robot.seen["head_camera"][0]                 # model 이 마지막으로 본 image
    ...
    colour = colour_name(image[max(v - 1, 0):v + 2, max(u - 1, 0):u + 2].reshape(-1, 3).mean(axis=0))
    marked = ruler(image)
    cv2.drawMarker(marked, (u, v), (0, 0, 255), cv2.MARKER_CROSS, 26, 2)
    return f"{sentence}. The pixel is {colour}; the red cross in the returned picture shows where you pointed.", marked
```

- tool 이 (문장, 그림) 을 돌려주면 agent loop 가 그 그림을 다음 입력에 넣음
- 색 이름 · 십자 = model 이 스스로 틀린 것을 알아챌 근거

### 쥐었는지 알려 주기 - robot_tools.py gripper 발췌

```python
# lessons/11_rua/robot_tools.py  Robot.gripper
if action == "close" and side in self.held and self.object_in_hand(side)[0] == self.held[side]:
    return f"{side} gripper is already closed and still holding something."
r = self.moveit.gripper(side, OPEN if action == "open" else CLOSE, EFFORT)
gap = r.position * 2000
held = r.stalled and r.position > CLOSE + 0.003          # 다 닫히기 전에 멈춤 = 무언가 쥠
...
return (f"{side} gripper closed and stopped at a gap of {gap:.0f} mm: " +
        ("it is holding something." if held else "it closed on nothing (the gap of an empty hand is 24 mm)."))
```

- 손가락 간격으로 쥠 여부를 판정해 문장으로 알림 → model 이 다음 행동을 고름
- 쥔 뒤에는 MoveIt planning scene 에 컵을 손에 붙임 (다음 경로 계획에 필요)

### system prompt - 03_arm_agent.py SYSTEM 발췌

```python
# lessons/11_rua/03_arm_agent.py
SYSTEM = f"""...
- locate(u, v) converts a pixel of the NEWEST image into a 3D point of the visible surface. Read u, v from the rulers
  every time: after the base or an arm has moved, objects are at other pixels. ...
- Grasp height: the fingers must close around the body of the object, not above it. For a cup standing on a table,
  locate a point of the table top right beside the cup to get the table height, and grasp 0.045 m above that.
- To grasp: open the gripper, move_hand to about 0.10 m before the object (smaller x) at the grasp height,
  then move_hand_by straight forward so the hand point is at the object centre, then close the gripper.
..."""
```

- tool 설명이 담지 못하는 것: 좌표계 · 팔이 닿는 범위 · grasp 순서와 높이
- 실패를 볼 때마다 한 줄씩 늘어난 규칙 (위 '실패에서 고친 것')

## 5. model 비교

### GPT version 별 결과와 Claude Fable 5.2

![주행 두 가지 · 팔 과제의 성공 횟수](bonus3_models.png){width=1000}

### 비교를 읽을 때 주의

- run 수가 model · 과제마다 1 ~ 5 번 → 순위가 아니라 경향으로 읽을 것
- GPT 는 `agent.py` 가 API 로 호출 (gpt-6.3-astra 는 `/v1/responses`, reasoning effort low)
- Claude Fable 5.2 는 API 가 아니라 Claude Code 세션이 `04_tool_server.py` 로 같은 tool 을 직접 호출 (image 를 보고 tool 하나씩)
- Claude 쪽은 공정한 비교가 아님: 이 harness 를 만든 세션이라 장면과 실패 사례를 이미 알고 있었고, 각 과제 1 번만 수행
- Claude 의 시간에는 Claude Code 의 tool 실행 대기가 포함됨

### round 하나의 크기

![model 별 입력 · 출력 token 과 지연](bonus3_tokens.png){width=1000}

### 외부 agent 로 해 보기 - 04_tool_server.py

```bash
# 터미널 2: tool server (끝나지 않는 명령 · "ready (arm); tools: ..." 가 나오면 준비 끝)
./scripts/robotworld exec python lessons/11_rua/04_tool_server.py arm
```

```bash
# 터미널 3: call 한 번 = tool 한 번
./scripts/robotworld exec python lessons/11_rua/04_tool_server.py call locate u=320 v=300
./scripts/robotworld exec python lessons/11_rua/04_tool_server.py call done
```

- server 는 계속 실행되는 명령 → call 은 다른 터미널에서 실행
- server 가 ready 를 출력하기 전이나 server 없이 call 하면 응답 없이 대기 (Ctrl+C 로 종료)
- 쓸 수 있는 tool 이름은 server 가 시작할 때 출력 · 없는 tool 을 부르면 refused: unknown tool
- 주행 tool (`rotate` · `point_at` 등) 은 server 를 `drive` 로 실행: `call rotate angle_deg=60`
- 매 call 뒤 model 이 볼 image: `/dev/shm/robotworld_rua/agent_view.jpg` (tool 이 준 그림은 `tool_view.jpg`)
- `done` 을 부르면 ground truth 채점 결과를 출력
- 다른 model · coding agent 를 같은 tool 에 붙여 비교할 때 사용

### 해 볼 것

- 지시문의 blue 를 yellow · pink 로 바꿔 실행 (어느 팔을 고르는지 보기)
- `--model gpt-4.1` 로 실행해 `locate` 의 십자가 어디에 찍히는지 `artifacts/rua_runs/` 의 `step*_tool.jpg` 로 확인
- SYSTEM 의 Grasp height 규칙을 지우고 실행해 gripper 결과 문장 비교
- 이어서 "Put it down 10 cm to the left" 를 지시문에 더해 놓기까지 시켜 보기
