"""Bonus (RUA): the agent loop. observe -> reason -> ONE tool call -> result -> observe ...

The model is a general vision-language model (config/llm.yaml, models.vision). It has had no robot training;
all it gets is the system prompt, the tool list, the tool results (sentences) and camera images.

    run(robot, task, tools, system)  ->  (summary, steps)

Each step is logged to artifacts/rua_runs/<time>/ (steps.jsonl + the images the model saw).
"""
import json
import time
from pathlib import Path

import cv2
from openai import BadRequestError

from warehouse_lecture.llm.client import LLM, tool_schema

MAX_STEPS = 30
KEEP_IMAGES = 3          # older images are dropped from the conversation (tokens); their tool results stay


def ruler(image, step=80):
    """Draw pixel rulers on the image border so the model can name a pixel (u right, v down)."""
    out = image.copy()
    h, w = out.shape[:2]
    for u in range(step, w, step):
        cv2.line(out, (u, 0), (u, 10), (0, 255, 255), 2)
        cv2.putText(out, str(u), (u - 14, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 255), 1, cv2.LINE_AA)
    for v in range(step, h, step):
        cv2.line(out, (0, v), (10, v), (0, 255, 255), 2)
        cv2.putText(out, str(v), (13, v + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 255), 1, cv2.LINE_AA)
    return out


def image_part(bgr):
    return LLM.image_content(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), detail="high", quality=90)


def drop_old_images(messages):
    seen = 0
    for m in reversed(messages):
        if m["role"] == "user" and isinstance(m["content"], list):
            seen += 1
            if seen > KEEP_IMAGES:
                m["content"] = [p if p["type"] == "text" else {"type": "text", "text": "(older image removed)"}
                                for p in m["content"]]


WHY = {"why": {"type": "string", "description": "One sentence, written BEFORE the other arguments: what you see in the "
                                                 "newest image (objects, where in the image) and why this call follows."}}


RESPONSES_API = set()        # models that refused function tools on chat completions in this run


def ask_responses(llm, model, messages, schemas):
    """The same round on /v1/responses: the conversation is the same, only the item format differs."""
    items = []
    for m in messages:
        if m["role"] == "tool":
            items.append({"type": "function_call_output", "call_id": m["tool_call_id"], "output": m["content"]})
        elif m["role"] == "assistant":
            for c in m["tool_calls"]:
                items.append({"type": "function_call", "call_id": c["id"], "name": c["function"]["name"],
                              "arguments": c["function"]["arguments"]})
        elif isinstance(m["content"], str):
            items.append({"role": m["role"], "content": m["content"]})
        else:
            parts = [{"type": "input_text", "text": p["text"]} if p["type"] == "text" else
                     {"type": "input_image", "image_url": p["image_url"]["url"], "detail": "high"} for p in m["content"]]
            items.append({"role": "user", "content": parts})
    tools = [{"type": "function", **t["function"]} for t in schemas]
    response = llm.client.responses.create(model=model, input=items, tools=tools, tool_choice="required",
                                           parallel_tool_calls=False, reasoning={"effort": "low"},
                                           max_output_tokens=4000, store=False)
    llm._record(model, response.usage, "rua")
    call = next(i for i in response.output if i.type == "function_call")
    return "", call.name, json.loads(call.arguments or "{}"), call.call_id


def ask(llm, model, messages, schemas):
    """One round: the model must answer with a tool call. Returns (said, name, args, call_id)."""
    old = model.startswith(("gpt-4", "gpt-3"))                  # newer models: no temperature, other token-limit name
    limit = {"max_tokens": 800, "temperature": 0.2} if old else {"max_completion_tokens": 4000}
    request = dict(model=model, messages=messages, tools=schemas, tool_choice="required", parallel_tool_calls=False, **limit)
    if model in RESPONSES_API:
        return ask_responses(llm, model, messages, schemas)
    try:
        response = llm.client.chat.completions.create(**request)
    except BadRequestError as error:                            # newer models take function tools only on /v1/responses
        if "reasoning_effort" not in str(error):
            raise
        RESPONSES_API.add(model)
        return ask_responses(llm, model, messages, schemas)
    llm._record(model, response.usage, "rua")
    message = response.choices[0].message
    call = message.tool_calls[0]                                # one tool per round
    return message.content or "", call.function.name, json.loads(call.function.arguments or "{}"), call.id


def run(robot, task, tools, system, *, camera="head_camera", rulers=False, max_steps=MAX_STEPS, log_dir=None, llm=None,
        model=None, why=True):
    """tools: {name: (description, parameters, function)}; function(**args) -> sentence. 'done' ends the run.

    why=True adds a required 'why' argument to every tool, so the model has to put what it sees into words
    before it acts (with tool_choice="required" most models otherwise answer with the bare call)."""
    llm = llm or LLM()
    model = model or llm.models["vision"]
    extra = WHY if why else {}
    tools = {n: (d, {**extra, **p}, f) for n, (d, p, f) in tools.items()}
    log = Path(log_dir or f"artifacts/rua_runs/{time.strftime('%m%d_%H%M%S')}")
    log.mkdir(parents=True, exist_ok=True)
    schemas = [tool_schema(n, d, p) for n, (d, p, _) in tools.items()]
    schemas.append(tool_schema("done", "Finish. Call this when the task is complete or cannot be completed.",
                               {**extra, "success": {"type": "boolean"}, "summary": {"type": "string"}}))

    def observation(step, text, extra_image=None):
        image, _, _ = robot.frame(camera)
        shown = ruler(image) if rulers else image
        cv2.imwrite(str(log / f"step{step:02d}.jpg"), shown)
        parts = [{"type": "text", "text": text}, image_part(shown)]
        if extra_image is not None:                                     # a tool may hand back a picture of its own
            cv2.imwrite(str(log / f"step{step:02d}_tool.jpg"), extra_image)
            parts[1:1] = [{"type": "text", "text": "Picture returned by the tool:"}, image_part(extra_image),
                          {"type": "text", "text": "Current camera image:"}]
        return {"role": "user", "content": parts}

    messages = [{"role": "system", "content": system},
                observation(0, f"Task: {task}\nThis is the current image of the {camera.replace('_', ' ')}. " + robot.get_scan())]
    steps, t0 = [], time.monotonic()
    for step in range(1, max_steps + 1):
        drop_old_images(messages)
        t_llm = time.monotonic()
        said, name, args, call_id = ask(llm, model, messages, schemas)
        think = time.monotonic() - t_llm
        entry = {"role": "assistant", "content": said or None,
                 "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}
        messages.append(entry)
        t_tool = time.monotonic()
        if name == "done":
            result = "finished"
        elif name not in tools:
            result = f"refused: unknown tool {name!r}"
        else:
            try:
                result = tools[name][2](**{k: v for k, v in args.items() if k in tools[name][1] and k != "why"})
            except Exception as error:                                  # a tool must answer, never crash the loop
                result = f"failed: {type(error).__name__}: {error}"
        picture = None
        if isinstance(result, tuple):                                   # (sentence, picture)
            result, picture = result
        act = time.monotonic() - t_tool
        messages.append({"role": "tool", "tool_call_id": call_id, "content": result})
        record = dict(step=step, tool=name, args=args, result=result, said=args.get("why") or said, model=model,
                      llm_s=round(think, 2), tool_s=round(act, 2), t=round(time.monotonic() - t0, 1))
        steps.append(record)
        with (log / "steps.jsonl").open("a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        shown = ", ".join(f"{k}={v}" for k, v in args.items() if k != "why")
        print(f"[{step:2d}] {name}({shown})  LLM {think:.1f} s, tool {act:.1f} s", flush=True)
        if args.get("why") or said:
            print(f"     why: {args.get('why') or said}", flush=True)
        print(f"     -> {result}", flush=True)
        if name == "done":
            print(f"cost ${llm.session_cost:.4f}, {time.monotonic() - t0:.0f} s, log {log}")
            return args, steps
        messages.append(observation(step, "Image after that tool call.", picture))
    print(f"step limit ({max_steps}) reached; cost ${llm.session_cost:.4f}, log {log}")
    return {"success": False, "summary": "step limit reached"}, steps
