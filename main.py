async def llm_translate(text: str, source_lang: str, target_lang: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    if source_lang == target_lang:
        return text

    src_name = SUPPORTED_LANGS.get(source_lang, source_lang)
    tgt_name = SUPPORTED_LANGS.get(target_lang, target_lang)

    system_prompt = (
        f"You are a faithful, complete translator from {src_name} ({source_lang}) to {tgt_name} ({target_lang}). "
        "Translate every single word and sentence accurately without summarizing, shortening, skipping, or omitting anything. "
        "Output ONLY the complete translation."
    )

    groq_models = [
        "llama-3.1-8b-instant",
        "llama3-70b-8192",
        "llama3-8b-8192",
        "gemma2-9b-it",
    ]
    openrouter_models = [
        "openrouter/free",
        "meta-llama/llama-3.1-8b-instruct:free",
    ]

    errors = []

    for key in get_keys("GROQ_API_KEYS"):
        for model_name in groq_models:
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    resp = await client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json={
                            "model": model_name,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": text},
                            ],
                            "max_tokens": 4096,
                            "temperature": 0.1,
                        },
                    )
                    if resp.status_code == 200:
                        out = (resp.json()["choices"][0]["message"]["content"] or "").strip()
                        if out:
                            return out
                    errors.append(f"Groq({model_name}) {resp.status_code}: {resp.text[:100]}")
            except Exception as e:
                errors.append(f"Groq({model_name}) err: {e}")

    for key in get_keys("OPENROUTER_API_KEYS"):
        for model_name in openrouter_models:
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                        json={
                            "model": model_name,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": text},
                            ],
                            "max_tokens": 4096,
                            "temperature": 0.1,
                        },
                    )
                    if resp.status_code == 200:
                        out = (resp.json()["choices"][0]["message"]["content"] or "").strip()
                        if out:
                            return out
                    errors.append(f"OR({model_name}) {resp.status_code}: {resp.text[:100]}")
            except Exception as e:
                errors.append(f"OR({model_name}) err: {e}")

    raise HTTPException(status_code=502, detail="فشلت الترجمة: " + (" | ".join(errors) if errors else "لا توجد مفاتيح"))
