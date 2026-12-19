# 11_rua — Bonus: RUA (Robot-Use Agent)

범용 VLM 이 PL-2M 을 tool 로 사용하는 예제임. 지도 · Nav2 · pick skill · object detector 를 쓰지 않음.

- `rua_tap.py`: camera handler. head camera 의 RGB · depth · camera 행렬을 `/dev/shm/robotworld_rua` 에 기록
- `robot_tools.py`: tool layer (`get_scan` · `move` · `rotate` · `locate` · `move_hand` · `move_hand_by` · `gripper` · `arm_pose`) 와 안전 guard
- `agent.py`: agent loop (observe → reason → tool 하나 → result)
- `01_tools_by_hand.py`: LLM 없이 tool 확인
- `02_drive_agent.py`: 주행 agent (`--point` · `--look` · `--no-scan` · `--model`)
- `03_arm_agent.py`: 팔 agent (`--model`)
- `04_tool_server.py`: 같은 tool 을 외부 agent 가 쓰도록 여는 server (`drive | arm`, `call <tool> k=v`)

## 실행

```bash
# 주행
./scripts/robotworld drive rviz:=false spawn:=7.65,-3.4,0 camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
./scripts/robotworld exec python lessons/11_rua/02_drive_agent.py --point --model gpt-6.3-astra \
  "Go to the drinks stand and stop in front of it, as close as the robot can get. The drinks stand is a white counter with a pink top; a pink, a blue and a yellow cup stand on it."

# 팔
./scripts/robotworld start rviz:=false spawn:=drinks camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
./scripts/robotworld exec python lessons/11_rua/03_arm_agent.py --model gpt-6.3-astra "Pick up the blue cup and hold it in the carry pose."
```

- `.env` 에 `OPENAI_API_KEY` 필요
- 실행 기록: `artifacts/rua_runs/<시각>/` (`steps.jsonl` + model 이 본 image)
- 마지막 줄의 `ground truth` 는 simulator 의 실제 값으로 낸 채점 결과임 (model 의 `done(success)` 와 다를 수 있음)
