# FastAPI-Iris ⚡️

Bring the power of Erlang-style actors and a distributed service mesh to your FastAPI applications.

**FastAPI-Iris** is a high-performance extension that wraps the [Iris distributed runtime fabric](https://github.com/SSL-ACTX/iris). It allows your FastAPI application to dispatch asynchronous, fault-tolerant background tasks using high-concurrency actors, fully integrated with the FastAPI `lifespan` and `async/await` ecosystem.

📖 **[Full Usage Documentation](docs/usage.md)**

-----

## 🚀 Features

  * **Async-First Design**: Optimized for the FastAPI event loop, providing non-blocking utilities like `selective_recv` for high-concurrency request-response patterns.
  * **Zero-Boilerplate Actors**: Use the `@actor` decorator to spin up background workers that process events outside the web request cycle.
  * **Self-Healing Workers**: Use `@supervised_actor` to create path-scoped actors that the Iris runtime automatically restarts if they crash.
  * **Seamless Serialization**: Automatically serializes Python payloads into JSON bytes (supporting `orjson`) while preserving raw `bytes`/`bytearray`/`memoryview` payloads.
  * **Batch & Backpressure Messaging**: Use `send_many`/`send_named_many` for batched delivery and `send_with_backpressure` for feedback during bursts.
  * **Distributed Mesh Ready**: Communicate across server boundaries using Iris's built-in TCP mesh protocol.

-----

## 📦 Installation

Ensure you have the core Iris runtime and FastAPI installed:

```bash
pip install fastapi-iris
```

Or install the latest version directly from GitHub:

```bash
pip install git+https://github.com/SSL-ACTX/fastapi-iris.git
```

> [!NOTE]
> Requires Python \>= 3.9 and the `iris` core package.

-----

## ⚡ Quick Start

FastAPI-Iris integrates directly into the FastAPI lifecycle. Here is a complete example featuring background logging and a fault-tolerant payment worker.

```python
from fastapi import FastAPI, Request
from fastapi_iris import FastAPIIris

# 1. Initialize the extension
iris_ext = FastAPIIris()

# 2. Define a background actor
@iris_ext.actor("logger", budget=100)
def log_worker(payload: dict):
    print(f"[Iris] Logging event: {payload}")

# 3. Define a supervised, self-healing actor
@iris_ext.supervised_actor("/svc/payments")
def payment_worker(payload: dict):
    if payload.get("amount", 0) < 0:
        raise ValueError("Invalid amount! Supervisor will restart me.")
    print(f"[Iris] Processing payment of ${payload['amount']}")

# 4. Create FastAPI app with Iris lifespan management
app = FastAPI(lifespan=iris_ext.lifespan)
iris_ext.init_app(app)

@app.post("/log")
async def track_event(data: dict):
    # Fire-and-forget to the background actor
    iris_ext.cast("logger", data)
    return {"status": "sent to logger"}

@app.post("/log/batch")
async def track_event_batch(items: list[dict]):
    # Batch-send events to the named actor
    accepted = iris_ext.send_named_many("logger", items)
    return {"accepted": accepted}

@app.post("/pay")
async def process_payment(amount: int):
    # Route to the supervised worker in the path registry
    iris_ext.cast_path("/svc/payments/worker", {"amount": amount})
    return {"status": "payment processing started"}
```

-----

## 📚 Documentation

For the complete API reference covering all spawn variants, timers, distributed mesh setup, hot-swapping, and mailbox inspection, see the **[Full Usage Guide](docs/usage.md)**.
