"""Compare carrying prior instructions forward with scoped login-page retrieval.

Run from the kit checkout with tiktoken and a cached o200k_base vocabulary.
No project files are sent to a model. The fixture uses the shipped skills.
"""
import json
import sys
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/software-delivery-kit/runtime"))
import context_compiler
import context_store
import context_decisions
import preferences
import workflow
from argparse import Namespace
from unittest.mock import patch
from context import MANAGED_SKILLS, KERNEL, deliver_context

BRIEF = """# LOGIN-01
Build a responsive sign-in page for an existing application. Use the existing
authentication client. A successful sign-in opens the dashboard. On failure,
show an accessible error and let the user retry. Never log credentials.
No account creation, password recovery, backend changes or deployment.
"""
STAGES = [
    ("Plan the page", "coordinator", "planning", ["slice-planning"],
     "Define the login page scope and acceptance cases for success, rejection and network failure."),
    ("Design the form", "developer", "design_form", ["ui-consistency", "accessibility"],
     "Design email and password fields, labels, keyboard focus, loading states and accessible error text."),
    ("Connect sign-in", "developer", "connect_client", ["ui-consistency"],
     "Submit through the existing authentication client. Prevent duplicate submissions and redirect on success."),
    ("Run smoke checks", "developer", "task_completed", ["department-delegation", "verification-evidence"],
     "Exercise failed sign-in, retry, offline recovery and dashboard redirect. Hand off smoke evidence to QA."),
    ("Verify acceptance", "qa", "ready_for_review", ["department-delegation", "verification-evidence", "accessibility"],
     "Reuse passing smoke checks. Check the remaining keyboard and screen reader acceptance cases on narrow screens."),
    ("Close the slice", "coordinator", "closure", ["slice-operations", "board-reconciliation", "verification-evidence"],
     "Reconcile the sign-in cards with QA results and record remaining release gates. Do not deploy."),
]
CLOSE = ".agents/skills/slice-operations/references/close.md"


def decision_packet(db, root, result, role, operation):
    """Model eligible handoffs with a single synthetic parent and child."""
    scope = "P" if role == "coordinator" else "A"
    status = {"task_completed": "in_progress", "ready_for_review": "review"}.get(operation, "done")
    state = {
        "issues": [dict(id="P", title="Feature", status="review", milestone="M"),
                   dict(id="A", parentId="P", title="Task", status=status, milestone="M")],
        "workers": [],
        "coordination": {"qa": {"A": dict(result="pass", evidence="report")} if operation == "closure" else {}},
    }
    if operation in ("task_completed", "ready_for_review", "closure"):
        if not context_decisions.verified_sources(db, root, role, operation):
            raise ValueError(f"Unverified decision sources for {operation}")
        result = context_decisions.prepare(result, state, scope, role, operation, preferences.FEATURES)
        if result.get("decision", {}).get("blocked", True):
            raise ValueError(f"Expected an eligible decision for {operation}")
    return scope, result


def benchmark(encode):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        paths = {"AGENTS.md": "AGENTS.md", CLOSE: CLOSE}
        paths.update({name: f".agents/skills/{name}/SKILL.md" for name in MANAGED_SKILLS})
        for path in paths.values():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / path).read_bytes())
        (root / "login.md").write_text("---\nid: login\ntype: rule\nmandatory: true\n---\n" + BRIEF,
                                      encoding="utf-8")
        paths["login"] = "login.md"
        for _, _, operation, skills, task in STAGES:
            key = "login-" + operation
            paths[key] = key + ".md"
            (root / paths[key]).write_text(
                f"---\nid: {key}\ntype: rule\nmandatory: true\ntriggers: [{operation}]\n"
                f"requires: [{', '.join(skills)}]\n---\n{task}\n", encoding="utf-8")
        with closing(context_store.connect(root)) as db:
            context_store.sync(db, root, list(paths.values()))
            # Both sides count passage bodies only. Never count an earlier
            # packet twice inside a single handoff or include future steps.
            retained = {}
            receipts = {}
            prior = {}
            rows = []
            for name, role, operation, skills, task in STAGES:
                result = context_compiler.compile_context(db, task, role, operation=operation)
                required = ["AGENTS.md", "login", "login-" + operation, *skills]
                if operation == "closure":
                    required.append(CLOSE)
                if result["missingMandatoryIds"] or not set(required) <= set(result["mandatoryIds"]):
                    raise ValueError(f"Incomplete mandatory coverage for {name}")
                supplied = {p["text"] for p in result["passages"] if p["mandatory"]}
                for key in required:
                    for row in db.execute("SELECT c.text FROM chunks c JOIN documents d ON d.id=c.document_id "
                                          "WHERE d.key=? ORDER BY c.start_line", (key,)):
                        if row[0] not in supplied:
                            raise ValueError(f"Missing mandatory passage for {name}: {key}")
                        prior.setdefault(row[0], None)
                manual = len(encode("\n".join(prior)))
                scoped = len(encode("\n".join(p["text"] for p in result["passages"])))
                receipt, previous = retained.get(role, (None, []))
                packet = deliver_context(result, root, role, retained=receipt)
                sent = packet["passages"]
                if packet.get("kernelReused"):
                    if previous + sent != result["passages"]:
                        raise ValueError(f"Incomplete reconstructed context for {name}")
                else:
                    retained[role] = (packet["kernelReceipt"], [p for p in sent if p["path"] in KERNEL])
                reused = len(encode("\n".join(p["text"] for p in sent)))
                scope, eligible = decision_packet(db, root, result, role, operation)
                short = deliver_context(eligible, root, role, scope, receipts.get(role), preferences.FEATURES)
                if "kernelReceipt" in short:
                    receipts[role] = short["kernelReceipt"]
                decisions = len(encode("\n".join(p["text"] for p in short["passages"])))
                rows.append({"stage": name, "manual": manual, "teamstaq": scoped,
                             "returning": reused, "decisions": decisions})
            return rows


# Authored examples, never represented as output from a live model.
# Use identical visible messages to isolate what the workflow adds.
CHAT = [
    ("Can you build me a login page? Make the task cards too, do QA and tell me what's ready. "
     "We already have sign-in. Keep it simple and make it work on my phone.",
     """Draft board
LOGIN-1 Form | To do | Email and password have labels and fit a phone screen.
LOGIN-2 Sign-in | To do | Open the dashboard on success. Show an error and allow retry on failure.
LOGIN-3 QA | To do | Check double clicks, offline retry, keyboard navigation and error announcements.
I'll leave deployment to you. How does the app sign people in?"""),
    ("It has signIn(email, password) in auth.js. It returns true if it works. Send them to /dashboard.",
     """Save this as login.html beside auth.js.
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sign in</title>
<style>
body { font: 1rem system-ui; margin: 2rem auto; max-width: 24rem; padding: 1rem }
form { display: grid; gap: .75rem }
input, button { font: inherit; padding: .8rem; min-width: 0 }
</style>
<main>
<h1>Sign in</h1>
<form>
  <label for="email">Email</label>
  <input id="email" type="email" autocomplete="username" required>
  <label for="password">Password</label>
  <input id="password" type="password" autocomplete="current-password" required>
  <button>Sign in</button>
  <p role="alert"></p>
</form>
</main>
<script type="module" src="login.js"></script>
</html>"""),
    ("Ok hook it up.", """Save this as login.js.
import { signIn } from './auth.js'
const form = document.querySelector('form')
const button = form.querySelector('button')
const error = form.querySelector('[role=alert]')
form.onsubmit = async event => {
  event.preventDefault()
  if (button.disabled) return
  button.disabled = true
  error.textContent = ''
  try {
    const ok = await signIn(form.querySelector('#email').value.trim(),
                            form.querySelector('#password').value)
    if (ok) {
      location.assign('/dashboard')
      return
    }
    error.textContent = 'Check your email and password and try again.'
  } catch {
    error.textContent = 'Could not sign in. Check your connection and retry.'
  }
  button.disabled = false
}"""),
    ("What happens if I tap twice or lose my connection?",
     "Code review: the button locks during sign-in. Both rejection and a network exception unlock it. "
     "Try a slow request and confirm one submission, then go offline, retry online and check the redirect. "
     "I haven't run these checks."),
    ("Do the QA too. Can someone use it without a mouse?",
     "Static review: the labels match the inputs, the form supports Enter and errors use a live alert. "
     "Browser QA is pending. Tab through the form, submit with Enter and confirm a screen reader announces "
     "the error once. Check for horizontal scrolling at 320px."),
    ("Update my cards and write a short release note.",
     "LOGIN-1 and LOGIN-2: drafted, awaiting browser checks. LOGIN-3: blocked on a running app. "
     "Draft release note: Added mobile sign-in with dashboard redirect and retry messages. "
     "No release approved or deployed."),
]


def compare_chat(encode):
    rows = benchmark(encode)
    prompts = replies = extra = 0
    for (prompt, reply), row in zip(CHAT, rows, strict=True):
        prompts += len(encode(prompt))
        replies += len(encode(reply))
        extra += row["returning"]
    return {"prompts": prompts, "replies": replies, "instructions": extra,
            "bare": prompts + replies, "teamstaq": prompts + replies + extra}


def intake_tokens(encode):
    """Count one compact, successful intake reply. No remote tracker access."""
    args = Namespace(kind=["code"], complexity="routine", card="APP-123", verified=True)
    with patch.object(workflow, "read_preferences", return_value={"tracker": "linear"}):
        reply = workflow.intake(ROOT, {"issues": []}, preferences.PRESETS["full-studio"], args)
    return len(encode(json.dumps(reply, separators=(",", ":"))))


if __name__ == "__main__":
    import tiktoken
    encode = tiktoken.get_encoding("o200k_base").encode_ordinary
    if sys.argv[1:] == ["--chat"]:
        print(json.dumps(compare_chat(encode), indent=2))
        sys.exit()
    rows = benchmark(encode)
    print(json.dumps({"stages": rows, "intakeTokens": intake_tokens(encode), "total": {k: sum(r[k] for r in rows)
                                               for k in ("manual", "teamstaq", "returning", "decisions")}}, indent=2))
