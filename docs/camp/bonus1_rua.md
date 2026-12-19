## 1. RUA 란

### Robot-Use Agent

![computer-use agent 와 robot-use agent](bonus1_what.png){width=1000}

### VLA 와 RUA

![VLA 와 RUA 비교](bonus1_vla_vs_rua.png){width=1000}

### RUA loop

![observe → reason → tool call 1 개 → 실행 → tool result](bonus1_loop.png){width=1000}

## 2. 무엇이 결과를 정하나

### interface 의 영향

![RUIBench · JustRUA 가 보고한 수치와 이 track 에서 조절하는 것](bonus1_interface.png){width=1000}

### RUA 의 약점

![latency · 신뢰성 · 성능 · 안전](bonus1_limits.png){width=1000}

## 3. PL-2M 으로 하는 RUA

### PL-2M 의 tool 목록

![tool 10 개와 하는 일](bonus1_pl2m_tools.png){width=1000}

### 앞 글의 LLM 과 다른 점

![LLM → RobotPlan → Task Manager 와 RUA](bonus1_vs_pipeline.png){width=1000}

### Bonus track 구성

![Bonus 1 개념 → Bonus 2 주행 RUA → Bonus 3 팔 RUA](bonus1_track.png){width=1000}

### 읽을거리

- [Phillip Isola, "Robot-use agents" (2026-09)](https://web.mit.edu/phillipi/www/writing/robot-use-agents.html)
- [RUIBench: What Makes a Good Robot-Use Interface?](https://arxiv.org/abs/2611.31115)
- [JustRUA: A Controlled Study of GPT-6 Robot-Use Agents](https://arxiv.org/abs/2611.16009)
- [Democratizing Robot-Use Agents: A Unified Harness with Open Models](https://arxiv.org/abs/2611.01560)
- [Emerge-Harness (학습한 VLA 를 skill 로 사용)](https://arxiv.org/abs/2612.22178)
- [NVIDIA, State of Robot VLA/WAM Research at ICLR 2027](https://research.nvidia.com/labs/srl/projects/vla-iclr-2027/)
- arXiv 글은 peer review 전 preprint 이며 수치는 저자들의 자체 보고임
