import os
import sys

# Windows Winsock Fix
if sys.platform == "win32":
    system_root = os.environ.get("SystemRoot") or os.environ.get("SYSTEMROOT") or "C:\\Windows"
    os.environ["SystemRoot"] = system_root
    os.environ["SYSTEMROOT"] = system_root

import joblib
import numpy as np
from src.text_preprocessing import clean_text_id
from src.news_extractor import extract_article_from_url, split_into_sentences
from src.models.generative_reasoner import GenerativeFactChecker

class HoaxDetectionService:
    def __init__(self, model_path=None):
        if model_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            model_path = os.path.join(base_dir, "saved_models", "svm_tfidf_pipeline.joblib")
        self.model_path = model_path
        self.pipeline = None
        self.feature_names = None
        self.coef = None
        self._load_model()

    def _load_model(self):
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"Model file {self.model_path} not found. Please train SVM first.")
        
        self.pipeline = joblib.load(self.model_path)
        tfidf = self.pipeline.named_steps['tfidf']
        clf = self.pipeline.named_steps['clf']
        
        self.feature_names = np.array(tfidf.get_feature_names_out())
        
        # Get LinearSVC coefficients
        if hasattr(clf, 'calibrated_classifiers_'):
            base_clf = clf.calibrated_classifiers_[0].estimator
        else:
            base_clf = clf
            
        if hasattr(base_clf, 'coef_'):
            self.coef = base_clf.coef_[0]
        else:
            self.coef = np.zeros(len(self.feature_names))

    def analyze_text(self, text: str, title: str = "", metadata: dict = None) -> dict:
        """
        Analyze a news text:
        - Overall Hoax / Valid classification & confidence
        - Sentence-level classification and risk rating
        - Word / N-Gram attributions (which words trigger hoax vs valid)
        - Highlighted HTML reconstruction
        """
        if not text or not text.strip():
            return {"status": "error", "error_msg": "Teks berita tidak boleh kosong."}

        # 1. Overall prediction
        combined_for_pred = f"{title}. {text}" if title else text
        probs = self.pipeline.predict_proba([combined_for_pred])[0]
        prob_valid = float(probs[0])
        prob_hoax = float(probs[1])
        
        is_hoax = prob_hoax >= 0.5
        label = "HOAX" if is_hoax else "VALID"
        confidence = prob_hoax if is_hoax else prob_valid

        # 2. Extract Top Contributing Words in the entire text
        top_hoax_words, top_valid_words = self._get_feature_contributions(combined_for_pred, top_k=12)

        # 3. Sentence-level analysis ("Bagian mana yang hoax")
        sentences = split_into_sentences(text)
        sentence_details = []
        high_risk_count = 0
        med_risk_count = 0
        low_risk_count = 0

        for idx, s in enumerate(sentences):
            s_clean = s.strip()
            if not s_clean:
                continue
            
            s_probs = self.pipeline.predict_proba([s_clean])[0]
            s_hoax_prob = float(s_probs[1])
            s_valid_prob = float(s_probs[0])

            # Get trigger words for this specific sentence
            s_hoax_words, s_valid_words = self._get_feature_contributions(s_clean, top_k=5)

            # Determine risk tier
            if s_hoax_prob >= 0.70:
                risk_tier = "high"
                risk_label = "Tinggi (Indikasi Kuat Hoaks)"
                badge_color = "red"
                high_risk_count += 1
            elif s_hoax_prob >= 0.45:
                risk_tier = "medium"
                risk_label = "Mencurigakan (Perlu Cek Fakta)"
                badge_color = "amber"
                med_risk_count += 1
            else:
                risk_tier = "low"
                risk_label = "Aman / Faktual"
                badge_color = "emerald"
                low_risk_count += 1

            sentence_details.append({
                "sentence_index": idx + 1,
                "text": s_clean,
                "prob_hoax": round(s_hoax_prob * 100, 1),
                "prob_valid": round(s_valid_prob * 100, 1),
                "risk_tier": risk_tier,
                "risk_label": risk_label,
                "badge_color": badge_color,
                "top_hoax_triggers": [w for w, _ in s_hoax_words],
                "top_valid_triggers": [w for w, _ in s_valid_words]
            })

        # 4. Generate highlighted HTML for interactive reader
        highlighted_html = self._build_highlighted_html(sentence_details)

        result = {
            "status": "success",
            "title": title or "Teks Berita",
            "verdict": label,
            "is_hoax": is_hoax,
            "confidence": round(confidence * 100, 1),
            "prob_hoax": round(prob_hoax * 100, 1),
            "prob_valid": round(prob_valid * 100, 1),
            "stats": {
                "total_sentences": len(sentence_details),
                "high_risk_sentences": high_risk_count,
                "medium_risk_sentences": med_risk_count,
                "low_risk_sentences": low_risk_count,
                "hoax_sentence_ratio": round((high_risk_count + med_risk_count) / max(1, len(sentence_details)) * 100, 1)
            },
            "top_hoax_words": top_hoax_words,
            "top_valid_words": top_valid_words,
            "sentences": sentence_details,
            "highlighted_html": highlighted_html,
            "metadata": metadata or {}
        }
        return result

    def analyze_url(self, url: str) -> dict:
        """Fetch article from URL, then analyze it."""
        article = extract_article_from_url(url)
        if article.get("status") == "error":
            return article

        analysis = self.analyze_text(
            text=article["full_text"],
            title=article.get("title", ""),
            metadata={
                "url": article.get("url"),
                "domain": article.get("domain"),
                "site_name": article.get("site_name"),
                "author": article.get("author"),
                "date": article.get("date"),
                "image": article.get("image")
            }
        )
        return analysis

    def explain_with_gemini(self, text: str, predicted_label: str, confidence: float, api_key: str = None) -> str:
        checker = GenerativeFactChecker(api_key=api_key)
        return checker.explain(text, predicted_label=predicted_label, confidence=confidence / 100.0)

    def _get_feature_contributions(self, text: str, top_k: int = 10):
        """Find the words/n-grams with the strongest positive (hoax) and negative (valid) weights."""
        tfidf = self.pipeline.named_steps['tfidf']
        vec = tfidf.transform([text]).toarray()[0]
        active_indices = np.where(vec > 0)[0]
        
        if len(active_indices) == 0:
            return [], []

        contributions = []
        for i in active_indices:
            word = self.feature_names[i]
            score = float(self.coef[i] * vec[i])
            contributions.append((word, score))

        # Positive = pushing to Hoax, Negative = pushing to Valid
        hoax_words = sorted([(w, round(s, 3)) for w, s in contributions if s > 0], key=lambda x: x[1], reverse=True)[:top_k]
        valid_words = sorted([(w, round(abs(s), 3)) for w, s in contributions if s < 0], key=lambda x: x[1], reverse=True)[:top_k]

        return hoax_words, valid_words

    def _build_highlighted_html(self, sentence_details: list) -> str:
        """Wrap each sentence in an interactive HTML span with data attributes and CSS classes."""
        html_parts = []
        for s in sentence_details:
            tier = s["risk_tier"]
            prob = s["prob_hoax"]
            idx = s["sentence_index"]
            triggers = ", ".join(s["top_hoax_triggers"][:3]) if s["top_hoax_triggers"] else "-"
            
            # Escape HTML in text
            escaped_text = (
                s["text"]
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;")
            )

            span = (
                f'<span class="sentence-mark tier-{tier}" '
                f'data-index="{idx}" '
                f'data-tier="{tier}" '
                f'data-prob="{prob}" '
                f'data-triggers="{triggers}" '
                f'title="Kalimat #{idx} | Skor Hoaks: {prob}% | Kata Pemicu: {triggers}">'
                f'{escaped_text} '
                f'</span>'
            )
            html_parts.append(span)

        return "".join(html_parts)

