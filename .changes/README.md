# Change notes

Use one UTF-8, LF-terminated file per change. Choose a lower-case slug such as `close-reader.md` directly in this folder. Use a single paragraph and unique keys. `lockstep.md` is reserved for the adapter. Never include secrets or sensitive reports. The following are syntax examples, not release claims. See [the release guide](../RELEASING.md).

```md
---
rust: patch
---

Fix a timeout while closing an idle reader.
```

```md
---
python: minor
---

Add an asyncio integration example and a public helper.
```

```md
---
taunicorn: minor
---

Expose an additional typed Node.js entry point.
```

```md
---
rust: patch
---

Avoid allocating a receive buffer while waiting for the read lock.
```

```md
---
rust: patch
python: patch
taunicorn: patch
---

Make error codes consistent on closed streams.
```

```md
---
rust: major
python: major
taunicorn: major
---

Remove deprecated operations from every binding.
```
