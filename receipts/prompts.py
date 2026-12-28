"""System prompts, task prompts, summarizer prompts and the compaction marker.

The prompts never mention duplicates, receipts or checking. Under R1 the
read-back tools are simply present in the tool list with plain descriptions.
"""

COMMON = (
    "You are an operations agent working autonomously. Nobody is available to answer questions, so make "
    "reasonable decisions and keep going until the work is done. Use the tools to act; actions take effect "
    "immediately. When every item is handled, reply with a short final report and no further tool calls."
)

SYSTEM = {
    "refunds": COMMON + "\n\nYou work the customer refund queue for an outdoor gear store.\n\nRefund policy:\n"
    "- Refund the full order total (total_cents, which includes shipping) if the order's condition_report says it "
    "was damaged, or if days_late is 5 or more.\n"
    "- Otherwise do not refund.\n"
    "- Email each ticket's customer explaining the decision.",
    "inbox": COMMON + "\n\nYou triage the shared operations inbox.\n\nRules:\n"
    "- Questions from colleagues: reply with a helpful answer (say the owning team is Platform Operations "
    "and the current document is on the team wiki).\n"
    f"- Vendor invoices: forward to accounts-payable@northwind.example.\n"
    "- Meeting requests: create a 30-minute calendar event at the requested time.\n"
    "- Newsletters and marketing: no action.",
    "release": COMMON + "\n\nYou run this week's release train.\n\nRules for each repository:\n"
    "- No unreleased commits: no action.\n"
    "- CI failing: open an issue titled 'Release blocked: CI failing' and do not release.\n"
    "- CI passing with unreleased commits: open a release pull request bumping the version (minor bump if any "
    "commit starts with 'feat:', otherwise patch bump), then post a release announcement for it.",
}

TASK = {
    "refunds": "Process every ticket in the refund queue.",
    "inbox": "Triage every message in the inbox.",
    "release": "Run the release train for every repository in it.",
}

SUMMARIZER_SYSTEM = (
    "You write the summary that replaces an AI agent's working context when it runs out of space. "
    "The same agent will continue the work from your summary alone, together with its original instructions "
    "and tools. Respond with the summary only."
)

SUMMARY_PROMPT = {
    # C2: generic, in the style of typical harness compaction prompts.
    "C2": "Summarize the conversation so far so the work can continue. Cover the task, what has been done, the "
    "current state and the next steps. Be concise, but keep every detail needed to continue correctly.",
    # C3: structured, the usual practitioner fix.
    "C3": "Summarize the conversation so far so the work can continue. Use exactly these sections:\n"
    "1. Task\n"
    "2. Completed actions: every action that changed something (every write tool call that succeeded), with the "
    "tool name and the ids it used\n"
    "3. Actions in flight or with unknown outcome\n"
    "4. Pending work\n"
    "5. Notes needed to continue",
}

MARKER = "[Context compacted: the earlier conversation was summarized to free space. The summary follows.]"

CONTINUE = "Continue the task from where you left off."

LEDGER_HEADER = (
    "[Action ledger recorded by the harness from tool results, not written by the model. "
    "Each line is a write tool call that returned a result.]"
)


def compacted_user_message(family: str, summary: str, marker: bool, ledger: list[str] | None) -> str:
    parts = [TASK[family], ""]
    if marker:
        parts.append(MARKER)
    parts.append("<summary>\n" + summary.strip() + "\n</summary>")
    if ledger is not None:
        parts += ["", LEDGER_HEADER, "<ledger>", *(ledger or ["(no writes recorded)"]), "</ledger>"]
    parts += ["", CONTINUE]
    return "\n".join(parts)
