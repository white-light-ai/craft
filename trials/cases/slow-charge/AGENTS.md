# Canteen

`app.mjs` holds the handlers the screens call. Each takes its outside services as an argument, so tests can pass their own.

- No packages. Node only. Run the tests with `node --test`.
- `queue.mjs` runs work after the answer has been sent. It delivers a job at least once, so a job may run twice.
- An order goes to the kitchen when its status is `paid`. The screen after ordering shows the receipt number.
