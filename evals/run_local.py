import asyncio
import json
import sys
from pathlib import Path

from mistralai.client import Mistral
from mistralai.client.errors import SDKError

from worker import knowledge_store, qa
from worker.config import load_settings

PACK = knowledge_store.bundled_knowledge()


async def main() -> None:
    settings = load_settings()
    client = Mistral()
    cases = [json.loads(line) for line in Path(__file__).with_name("qa_cases.jsonl").read_text().splitlines() if line]
    only = set(sys.argv[2:])
    for case in cases:
        if only and case["id"] not in only:
            continue
        for attempt in range(5):
            try:
                response = await client.chat.complete_async(
                    model=sys.argv[1] if len(sys.argv) > 1 else settings.qa_model,
                    temperature=0.1,
                    response_format={"type": "json_object"},
                    messages=[{"role": "system", "content": qa.system_prompt(PACK)}, {"role": "user", "content": case["question"]}],
                )
                break
            except SDKError as error:
                if "429" not in str(error) or attempt == 4:
                    raise
                await asyncio.sleep(10 * (attempt + 1))
        await asyncio.sleep(2)
        answer = qa.parse_answer(response.choices[0].message.content, settings.owner_user_id)
        print(json.dumps({"id": case["id"], "covered": answer.covered, "escalate": answer.needs_owner, "reply": qa.format_reply(answer, PACK)}, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
