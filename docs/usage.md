# FastAPI-Iris — Full Usage Guide

> **FastAPI-Iris** wraps the [Iris distributed runtime fabric](https://github.com/SSL-ACTX/iris) and exposes its API through a clean, FastAPI-native extension. It leverages the **Lifespan** protocol to manage the Iris runtime and provides async-first utilities for modern Python web development.

-----

## Table of Contents

1.  [Initialization](https://www.google.com/search?q=%231-initialization)
2.  [Decorators](https://www.google.com/search?q=%232-decorators)
      - [@actor](https://www.google.com/search?q=%2321-actor)
      - [@supervised\_actor](https://www.google.com/search?q=%2322-supervised_actor)
3.  [Smart Send Helpers](https://www.google.com/search?q=%233-smart-send-helpers)
4.  [Spawning Actors](https://www.google.com/search?q=%234-spawning-actors)
5.  [Messaging & Timers](https://www.google.com/search?q=%235-messaging--timers)
6.  [Local Name Registry](https://www.google.com/search?q=%236-local-name-registry)
7.  [Path Registry & Supervision](https://www.google.com/search?q=%237-path-registry--supervision)
8.  [Distributed Mesh (Multi-Node)](https://www.google.com/search?q=%238-distributed-mesh-multi-node)
9.  [Hot-Swapping Behavior](https://www.google.com/search?q=%239-hot-swapping-behavior)
10. [Lifecycle & Mailbox Inspection](https://www.google.com/search?q=%2310-lifecycle--mailbox-inspection)
11. [System Messages (PySystemMessage)](https://www.google.com/search?q=%2311-system-messages-pysystemmessage)
12. [Full Examples](https://www.google.com/search?q=%2312-full-examples)

-----

## 1\. Initialization

FastAPI-Iris uses the `lifespan` context manager to ensure the Iris runtime starts and stops correctly with your ASGI server.

```python
from fastapi import FastAPI
from fastapi_iris import FastAPIIris

iris_ext = FastAPIIris()

# Use the lifespan to manage Iris startup/shutdown
app = FastAPI(lifespan=iris_ext.lifespan)
iris_ext.init_app(app)
```

By calling `init_app`, the extension is also accessible via `app.state.iris` inside your routes.

-----

## 2\. Decorators

### 2.1 `@actor`

Spawns a **push actor** (green-thread) and registers it under a name when the application starts.

```python
@iris_ext.actor("order_events", budget=200, auto_json=True)
def handle_order(payload: dict):
    print(f"New order: {payload['order_id']}")
```

| Parameter | Type | Default | Description |
|---|---|---|---|
| `name` | `str` | required | Name used to target this actor via `cast()` |
| `budget` | `int` | `100` | Max messages processed per scheduling tick |
| `release_gil` | `bool` | `False` | Run in a thread that releases the GIL |
| `auto_json` | `bool` | `True` | Automatically parse incoming `bytes` as JSON |

-----

### 2.2 `@supervised_actor`

Spawns a **fault-tolerant worker** under a path supervisor. If the worker crashes, it is automatically restarted.

```python
@iris_ext.supervised_actor("/svc/payments", strategy="restartone")
def payment_handler(payload: dict):
    print(f"Processing payment: {payload}")
```

The worker is automatically registered at `{path}/worker`. You can target it using `iris_ext.cast_path("/svc/payments/worker", data)`.

-----

## 3\. Smart Send Helpers

These helpers handle serialization (`dict`/`list` -> JSON `bytes`) automatically.

Notes:
- `bytes`, `bytearray`, and `memoryview` are passed through as raw bytes payloads.
- Non-bytes payloads are encoded as JSON (or `str(payload)` fallback when JSON fails).

### `cast(target, payload)`

Sends a payload to a **named actor** or **PID**.

```python
iris_ext.cast("order_events", {"id": 123}) # Resolve name and send
iris_ext.cast(4294967296, {"id": 123})     # Send to PID directly
```

### `cast_path(path, payload)`

Sends a payload to an actor registered at a specific **hierarchical path**.

```python
iris_ext.cast_path("/svc/payments/worker", {"amount": 50})
```

### Batch helpers

`send_many(pid, payloads)` and `send_named_many(name, payloads)` serialize each payload and send as a batch, returning the number accepted by Iris.

```python
accepted = iris_ext.send_many(pid, [
    {"event": "a"},
    b"already-bytes",
    memoryview(b"mv"),
])
print("accepted", accepted)
```

-----

## 4\. Spawning Actors

Use these for manual control over actor lifetimes.

| Method | Description |
|---|---|
| `spawn(handler, ...)` | Standard push actor |
| `spawn_virtual(handler, ...)` | Lazily activated actor (starts on first message) |
| `spawn_child(parent, ...)` | Lifetime tied to the parent PID |
| `spawn_child_pool(parent, ...)` | Creates a pool of workers tied to a parent |

-----

## 5\. Messaging & Timers

### Direct send helpers

```python
iris_ext.send(pid, {"event": "single"})
iris_ext.send_named("logger", {"event": "named"})
iris_ext.send_named_many("logger", [{"i": 1}, {"i": 2}])
```

### Timers

```python
# Send once after 500ms
timer_id = iris_ext.send_after(pid, 500, {"type": "reminder"})

# Send every 1000ms
interval_id = iris_ext.send_interval(pid, 1000, {"type": "heartbeat"})

# Cancel
iris_ext.cancel_timer(timer_id)
```

### Selective Receive (Async)

Unlike the Flask version, `selective_recv` is natively `async` and does not block the FastAPI event loop.

```python
@app.get("/wait-for-reply")
async def wait_reply():
    # Await a message that matches the criteria
    msg = await iris_ext.selective_recv(my_pid, lambda m: m.get("id") == 123, timeout=5.0)
    return {"msg": msg}
```

### Backpressure-aware send

```python
ok, level = iris_ext.send_with_backpressure(pid, {"event": "burst"})
print(ok, level)  # level: NORMAL | HIGH | CRITICAL | None

size = iris_ext.mailbox_size(pid)
bp = iris_ext.mailbox_backpressure(pid)
```

-----

## 6\. Local Name Registry

```python
iris_ext.register("cache_manager", pid)
pid = iris_ext.resolve("cache_manager") # Returns None if not found
iris_ext.unregister("cache_manager")
```

-----

## 7\. Path Registry & Supervision

The path registry allows for hierarchical service discovery (e.g., `/clusters/node1/worker`).

```python
iris_ext.register_path("/svc/auth", pid)
pid = iris_ext.whereis_path("/svc/auth")

# List all children under a path
children = iris_ext.list_children("/svc")
```

-----

## 8\. Distributed Mesh (Multi-Node)

Bridge multiple FastAPI instances over TCP.

```python
# Start listening for remote messages
iris_ext.listen("0.0.0.0:9000")

# Resolve a PID on a remote node
remote_pid = await iris_ext.resolve_remote_py("192.168.1.10:9000", "logger")

# Send data to a remote node
iris_ext.send_remote("192.168.1.10:9000", remote_pid, {"data": "hello"})
```

-----

## 9\. Hot-Swapping Behavior

Update your actor logic live without losing the mailbox state.

```python
def new_logic(msg):
    print(f"Upgraded logic: {msg}")

iris_ext.hot_swap(pid, new_logic)
```

-----

## 10\. Lifecycle & Mailbox Inspection

```python
iris_ext.is_alive(pid)      # Boolean
iris_ext.mailbox_size(pid)  # Integer count
iris_ext.stop(pid)          # Gracefully stop the actor
```

-----

## 11\. System Messages (`PySystemMessage`)

Handle system events (like crashes or monitors) by checking the message type.

```python
from fastapi_iris import PySystemMessage

@iris_ext.actor("monitor_svc", auto_json=False)
def monitor_handler(msg):
    if isinstance(msg, PySystemMessage):
        print("System notification received!")
```

-----

## 12\. Full Examples

### Standard Application with Background Processing

```python
from fastapi import FastAPI
from fastapi_iris import FastAPIIris

iris_ext = FastAPIIris()

@iris_ext.actor("email_service")
def send_email(payload: dict):
    # Simulated long-running task
    print(f"Sending email to {payload['to']}...")

app = FastAPI(lifespan=iris_ext.lifespan)
iris_ext.init_app(app)

@app.post("/signup")
async def signup(email: str):
    # Fire and forget
    iris_ext.cast("email_service", {"to": email, "body": "Welcome!"})
    return {"message": "Signup processing"}
```
