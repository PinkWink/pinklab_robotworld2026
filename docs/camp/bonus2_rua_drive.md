## 1. 주행 RUA 의 과제

### 과제 · 출발점 · 채점

![지시문 · 출발점 · ground truth 채점](bonus2_task.png){width=1000}

### interface 세 단계

![camera 만 → + lidar → + depth 로 짚기](bonus2_interface.png){width=1000}

## 2. 실행: lessons/11_rua

### 준비: API key

```bash
cp .env.example .env     # OPENAI_API_KEY=sk-... 기입 (수업용 key 는 이 글 댓글의 첨부 파일)
```

### 터미널 1: simulator

```bash
./scripts/robotworld drive rviz:=false spawn:=7.65,-3.4,0 \
  camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
```

- `rua_tap.py`: head camera 의 RGB · depth · camera 행렬을 `/dev/shm/robotworld_rua` 에 기록 (이 simulator 는 image topic 이 없음)
- `spawn:=7.65,-3.4,0`: 음료대 1.6 m 앞에서 옆을 보고 시작

### 터미널 2: LLM 없이 tool 확인

```bash
./scripts/robotworld exec python lessons/11_rua/01_tools_by_hand.py
```

### 터미널 2: 주행 agent

```bash
./scripts/robotworld exec python lessons/11_rua/02_drive_agent.py --point --model gpt-6.3-astra \
  "Go to the drinks stand and stop in front of it, as close as the robot can get. The drinks stand is a white counter with a pink top; a pink, a blue and a yellow cup stand on it."
```

- `--point`: `point_at` tool 과 pixel 눈금 추가 · `--no-scan`: lidar tool 제거 · `--model`: 기본은 `llm.yaml` 의 `models.vision`

### model 이 본 image

![시작 → rotate → 정면 → guard 정지](bonus2_run.png){width=1000}

### 실행 결과: 성공한 run

![tool call 7 번, 48 s, ground truth: AT the stand](bonus2_cli_run.png){width=1000}

### 실행 결과: point_at 없이

![1 m 못 미쳐 멈추고 success=True 로 보고](bonus2_cli_fail.png){width=1000}

## 3. 결과

### interface 별 결과

![가까운 출발, 설정마다 3 번](bonus2_result.png){width=1000}

### model 의 말과 실제

![success=True 29 번 중 실제 도착 10 번](bonus2_said.png){width=1000}

### home 출발

![사람 · 테이블이 사이에 있을 때](bonus2_home.png){width=1000}

## 4. 코드

### tool 목록 - 02_drive_agent.py make_tools 발췌

```python
# lessons/11_rua/02_drive_agent.py
num = {"type": "number"}
tools = {
    "move": ("Drive straight. + forward, - backward, metres.", {"distance_m": num}, robot.move),
    "rotate": ("Turn in place. + left (counter-clockwise), - right, degrees.", {"angle_deg": num}, robot.rotate),
    "get_scan": ("Lidar: nearest obstacle distance in eight directions and the free distance straight ahead.", {}, robot.get_scan),
}
if point:
    tools["point_at"] = ("Depth camera: direction and distance of the surface at pixel (u, v) of the newest image. "
                         "Read u, v from the yellow rulers on the image border.", {"u": num, "v": num},
                         lambda u, v: point_at(robot, u, v))
```

- tool 하나 = (설명, 인자, 함수). 설명 문장과 인자 이름의 단위 (`distance_m` · `angle_deg`) 가 model 이 읽는 전부
- 함수는 문장을 돌려줌 → 그 문장이 다음 round 의 입력

### 안전 guard - robot_tools.py move 발췌

```python
# lessons/11_rua/robot_tools.py  Robot.move
d = max(-MAX_MOVE, min(MAX_MOVE, asked))                 # 한 번에 1.0 m 까지
while self.sim_time() < deadline and time.monotonic() < guard:
    ...
    free = self.free(direction)                          # lidar: 몸체 앞 여유 거리
    if free < margin + BRAKE:
        reason = f" stopped by the safety guard: an obstacle is close {side}."
        break
    self.publish(sign * min(SPEED, max(0.04, remaining * 1.5)), 0.0)
self.stop()
return f"moved {sign * travelled:+.2f} m of {d:+.2f} m{note}.{reason} " + self.pose_text()
```

- 이동량 제한과 정지는 tool 안에서 강제 → model 이 무엇을 요청해도 같음
- 결과 문장: 요청한 값 · 실제 이동량 · 멈춘 이유 · 출발점 기준 pose

### pixel 을 거리 · 각도로 - 02_drive_agent.py point_at 발췌

```python
# lessons/11_rua/02_drive_agent.py
def point_at(robot, u, v):
    p, sentence = robot.locate(u, v)                     # depth + camera 행렬 → robot 기준 x · y · z
    if p is None:
        return sentence
    bearing, ground = math.degrees(math.atan2(p[1], p[0])), math.hypot(p[0], p[1])
    return (f"pixel ({u:.0f}, {v:.0f}) is a surface {ground:.2f} m from the robot centre, {abs(bearing):.0f} deg to the "
            f"{'left' if bearing > 0 else 'right'}, {p[2]:.2f} m above the floor. To face it: rotate({bearing:+.0f}). "
            f"The robot body would touch it after about {max(ground - FRONT, 0):.2f} m of driving.")
```

- model 은 pixel 만 고름 → 기하 계산은 code 가 함
- 결과에 다음 tool call (`rotate(+31)`) 을 그대로 적어 줌

### agent loop - agent.py run 발췌

```python
# lessons/11_rua/agent.py  run
for step in range(1, max_steps + 1):
    drop_old_images(messages)                            # image 는 최근 3 장만 남김
    said, name, args, call_id = ask(llm, model, messages, schemas)     # tool_choice="required", tool 하나
    messages.append({"role": "assistant", "content": said or None, "tool_calls": [...]})
    if name == "done":
        result = "finished"
    else:
        result = tools[name][2](**{k: v for k, v in args.items() if k in tools[name][1] and k != "why"})
    messages.append({"role": "tool", "tool_call_id": call_id, "content": result})
    messages.append(observation(step, "Image after that tool call.", picture))
```

- round 하나 = model 호출 1 번 + tool 1 개 + 새 image 1 장
- `why`: 모든 tool 에 더한 필수 인자 (본 것 + 고른 이유). `tool_choice="required"` 에서는 이것이 없으면 model 이 아무 말 없이 tool 만 부름

### 해 볼 것

- 같은 명령에서 `--point` 를 빼고, 이어서 `--no-scan` 을 더해 멈춘 거리 비교
- `spawn:=` 을 빼고 (home 출발) 실행해 어디서 멈추는지, `done` 이 뭐라고 하는지 보기
- `--look` (6 방향을 한 장으로 돌려주는 `look_around`) 을 더해 home 출발 다시 실행
- 지시문을 "Find the stand with three cups" 로 바꿔 어디로 가는지 보기
