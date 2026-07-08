from typing import Any

from app.core.logging import get_logger
from app.domain.entities.crisis_event import CrisisEvent, NLPSummary

logger = get_logger(__name__)


class NLPProcessor:
    def __init__(self):
        self._spacy_model = None
        self._summarizer = None
        self._sentiment_analyzer = None
        self._sentence_encoder = None
        self._model_loaded = False
        self._load_models()

    def _load_models(self) -> None:
        self._load_spacy()
        self._load_transformers()

    def _load_spacy(self) -> None:
        try:
            import spacy

            try:
                self._spacy_model = spacy.load("en_core_web_sm")
                logger.info("spacy_model_loaded")
            except OSError:
                logger.warning("spacy_model_not_found_downloading")
                import subprocess

                subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"], check=True)
                self._spacy_model = spacy.load("en_core_web_sm")
        except Exception as exc:
            logger.warning("spacy_load_failed", error=str(exc))

    def _load_transformers(self) -> None:
        try:
            from transformers import pipeline

            self._sentiment_analyzer = pipeline(
                "sentiment-analysis",
                model="distilbert-base-uncased-finetuned-sst-2-english",
                truncation=True,
                max_length=512,
            )
            logger.info("sentiment_analyzer_loaded")
            self._model_loaded = True
        except Exception as exc:
            logger.warning("transformer_load_failed", error=str(exc))

    def _detect_language(self, text: str) -> str:
        if not text or len(text) < 10:
            return "en"
        try:
            from langdetect import detect

            return detect(text)
        except Exception:
            return "en"

    def _extract_entities(self, text: str) -> list[dict[str, Any]]:
        if not self._spacy_model or not text:
            return []
        try:
            doc = self._spacy_model(text[:1000])
            entities = []
            for ent in doc.ents:
                entities.append(
                    {
                        "text": ent.text,
                        "label": ent.label_,
                        "description": self._spacy_model.vocab.strings[ent.label_]
                        if ent.label_
                        else "",
                        "start": ent.start_char,
                        "end": ent.end_char,
                    }
                )
            seen = set()
            unique_entities = []
            for ent in entities:
                key = (ent["text"], ent["label"])
                if key not in seen:
                    seen.add(key)
                    unique_entities.append(ent)
            return unique_entities[:20]
        except Exception as exc:
            logger.warning("entity_extraction_failed", error=str(exc))
            return []

    def _extract_keywords(self, text: str) -> list[str]:
        if not self._spacy_model or not text:
            return []
        try:
            doc = self._spacy_model(text[:2000])
            keywords = []
            for chunk in doc.noun_chunks:
                if len(chunk.text) > 3 and chunk.text.lower() not in self._get_stopwords():
                    keywords.append(chunk.text.lower())
            for token in doc:
                if (
                    token.is_alpha
                    and not token.is_stop
                    and token.pos_ in ("NOUN", "PROPN", "ADJ")
                    and len(token.text) > 3
                    and token.lemma_.lower() not in keywords
                ):
                    keywords.append(token.lemma_.lower())

            seen = set()
            unique_keywords = []
            for kw in keywords:
                if kw not in seen:
                    seen.add(kw)
                    unique_keywords.append(kw)
            return unique_keywords[:15]
        except Exception as exc:
            logger.warning("keyword_extraction_failed", error=str(exc))
            return []

    def _get_stopwords(self) -> set:
        return {"the", "a", "an", "this", "that", "these", "those", "it", "its", "they", "their"}

    def _analyze_sentiment(self, text: str) -> tuple[float, str]:
        if not text:
            return 0.0, "neutral"

        if self._sentiment_analyzer:
            try:
                truncated = text[:512]
                result = self._sentiment_analyzer(truncated)[0]
                label = result["label"].lower()
                score = result["score"]
                if label == "negative":
                    return -score, "negative"
                elif label == "positive":
                    return score, "positive"
                return 0.0, "neutral"
            except Exception as exc:
                logger.warning("sentiment_analysis_failed", error=str(exc))

        return self._rule_based_sentiment(text)

    def _rule_based_sentiment(self, text: str) -> tuple[float, str]:
        text_lower = text.lower()
        negative_words = {
            "disaster",
            "catastrophe",
            "tragedy",
            "death",
            "kill",
            "destroy",
            "crisis",
            "emergency",
            "critical",
            "severe",
            "devastating",
            "casualties",
            "collapse",
            "explosion",
            "attack",
            "violence",
            "flood",
            "fire",
            "earthquake",
        }
        positive_words = {"rescue", "recovery", "relief", "aid", "help", "safe", "evacuated"}

        neg_count = sum(1 for word in negative_words if word in text_lower)
        pos_count = sum(1 for word in positive_words if word in text_lower)

        if neg_count > pos_count * 2:
            return -0.7, "negative"
        elif neg_count > pos_count:
            return -0.4, "negative"
        elif pos_count > neg_count:
            return 0.3, "positive"
        return 0.0, "neutral"

    def _generate_summary(self, text: str, max_length: int = 200) -> str:
        if not text:
            return ""

        if len(text) <= max_length:
            return text

        if self._summarizer:
            try:
                result = self._summarizer(
                    text[:1024],
                    max_length=max_length,
                    min_length=30,
                    do_sample=False,
                )
                return result[0]["summary_text"]
            except Exception as exc:
                logger.warning("summarizer_failed", error=str(exc))

        sentences = text.replace(".", ". ").split(". ")
        summary = ""
        for sentence in sentences:
            if len(summary) + len(sentence) <= max_length:
                summary += sentence + ". "
            else:
                break
        return summary.strip() or text[:max_length]

    def _generate_embedding(self, text: str) -> list[float]:
        if not text:
            return [0.0] * 384

        if self._sentence_encoder:
            try:
                embedding = self._sentence_encoder.encode(text[:512])
                return embedding.tolist()
            except Exception as exc:
                logger.warning("embedding_generation_failed", error=str(exc))

        return [0.0] * 384

    async def process(self, event: CrisisEvent) -> NLPSummary:
        text = f"{event.title}. {event.description}"
        text = text.strip()

        language = self._detect_language(text)
        entities = self._extract_entities(text)
        keywords = self._extract_keywords(text)
        sentiment_score, sentiment_label = self._analyze_sentiment(text)
        summary_text = self._generate_summary(text)
        embedding = self._generate_embedding(summary_text)

        return NLPSummary(
            event_id=event.id,
            summary_text=summary_text,
            entities=entities,
            keywords=keywords,
            sentiment_score=round(sentiment_score, 4),
            sentiment_label=sentiment_label,
            detected_language=language,
            embedding_vector=embedding,
        )

    async def batch_process(self, events: list[CrisisEvent]) -> list[NLPSummary]:
        results = []
        for event in events:
            try:
                summary = await self.process(event)
                results.append(summary)
            except Exception as exc:
                logger.error("nlp_batch_process_error", event_id=str(event.id), error=str(exc))
        return results
