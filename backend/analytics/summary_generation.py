
import re
from collections import Counter
from datetime import date

from backend.ingestion.feed_manager import get_processed_articles
from backend.analytics.keyword_analysis import (
    extract_keywords_from_articles,
    CATEGORY_KEYWORDS
)
from backend.analytics.keyword_frequency import calculate_keyword_frequency


STOP_WORDS = {
    "the", "is", "are", "was", "were", "a", "an",
    "and", "or", "but", "in", "on", "at", "to",
    "of", "for", "with", "by", "from", "as", "it",
    "this", "that", "these", "those", "has", "have",
    "had", "be", "been", "being", "its", "their",
    "they", "them", "he", "she", "we", "you",
    "will", "would", "can", "could", "may", "might",
    "about", "into", "than", "then", "also", "such"
}


def split_sentences(text):
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())

    return [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
    ]


def calculate_sentence_scores(sentences):
    word_frequencies = Counter()

    for sentence in sentences:
        words = re.findall(
            r'\b[a-zA-Z]{3,}\b',
            sentence.lower()
        )

        for word in words:
            if word not in STOP_WORDS:
                word_frequencies[word] += 1

    sentence_scores = {}

    for index, sentence in enumerate(sentences):
        words = re.findall(
            r'\b[a-zA-Z]{3,}\b',
            sentence.lower()
        )

        meaningful_words = [
            word for word in words
            if word not in STOP_WORDS
        ]

        if len(words) < 8 or len(words) > 40:
            sentence_scores[index] = 0
            continue

        if len(meaningful_words) < 4:
            sentence_scores[index] = 0
            continue

        score = sum(
            word_frequencies[word]
            for word in meaningful_words
        )

        score = score / len(meaningful_words)

        if index == 0:
            score *= 1.3
        elif index == 1:
            score *= 1.1

        sentence_scores[index] = score

    return sentence_scores


def generate_summary(article, max_sentences=3, max_words=50):

    text = (
        article.get("text")
        or article.get("abstract")
        or article.get("description")
        or ""
    )

    if not str(text).strip():
        return article.get("title", "Summary unavailable")

    sentences = split_sentences(str(text))

    if not sentences:
        return article.get("title", "Summary unavailable")

    scores = calculate_sentence_scores(sentences)

    ranked_sentences = sorted(
        scores,
        key=scores.get,
        reverse=True
    )

    selected_indices = []
    total_words = 0

    for index in ranked_sentences:

        if scores[index] <= 0:
            continue

        sentence_word_count = len(
            sentences[index].split()
        )

        if len(selected_indices) >= max_sentences:
            break

        if total_words + sentence_word_count > max_words:
            continue

        selected_indices.append(index)
        total_words += sentence_word_count

    if not selected_indices:
        return article.get("title", "Summary unavailable")

    selected_indices.sort()

    return " ".join(
        sentences[index]
        for index in selected_indices
    )


# Get publication date safely
def get_article_date(article):

    article_date = article.get("date")

    if not article_date:
        return date.min

    if isinstance(article_date, date):
        return article_date

    date_text = str(article_date).strip()

    try:
        return date.fromisoformat(date_text[:10])

    except (ValueError, TypeError):
        try:
            return date(int(date_text[:4]), 1, 1)
        except (ValueError, TypeError):
            return date.min


def generate_summaries(articles):

    # Step 1: Extract keywords from all articles
    processed_articles = extract_keywords_from_articles(articles)

    # Step 2: Calculate overall keyword frequency
    frequency_results = calculate_keyword_frequency(
        processed_articles
    )

    keyword_frequency = frequency_results["All Time"]

    # Step 3: Calculate keyword frequency separately
    # for each technology category

    category_frequency = {
        category: 0
        for category in CATEGORY_KEYWORDS
    }

    for article in processed_articles:

        category = article.get(
            "category",
            "Emerging Tech (General)"
        )

        if category not in category_frequency:
            category_frequency[category] = 0

        article_keywords = article.get("keywords", {})

        # Count only keywords belonging to this category
        category_keywords = CATEGORY_KEYWORDS.get(
            category, []
        )

        for keyword in category_keywords:

            category_frequency[category] += (
                article_keywords.get(keyword, 0)
            )

    # Step 4: Rank categories in descending order
    ranked_categories = sorted(
        category_frequency,
        key=lambda category: (
            -category_frequency[category],
            category
        )
    )

    category_rank = {
        category: index
        for index, category in enumerate(ranked_categories)
    }

    print("\n========== EMERGING TECHNOLOGY RANKING ==========")

    for category in ranked_categories:
        print(
            category,
            "->",
            category_frequency[category]
        )

    # Step 5: Sort articles by category first,
    # then by publication date (newest to oldest)

    def get_article_rank(article):

        category = article.get(
            "category",
            "Emerging Tech (General)"
        )

        technology_rank = category_rank.get(
            category,
            len(category_rank)
        )

        article_date = get_article_date(article)

        return (
            technology_rank,
            -article_date.toordinal()
        )

    sorted_articles = sorted(
        processed_articles,
        key=get_article_rank
    )

    # Step 6: Display sorted article order

    print("\n========== SORTED ARTICLE ORDER ==========")

    for article in sorted_articles:
        print(
            article.get("category"),
            "|",
            article.get("date"),
            "|",
            article.get("title")
        )

    # Step 7: Generate summaries

    summarized_articles = []

    for article in sorted_articles:

        article_copy = article.copy()

        article_copy["summary"] = generate_summary(article)

        summarized_articles.append(article_copy)

    return summarized_articles


if __name__ == "__main__":

    articles = get_processed_articles()

    summarized_articles = generate_summaries(articles)

    print("\n========== ARTICLE SUMMARIES ==========\n")

    for article in summarized_articles:

        print(f"Title: {article.get('title', 'Untitled')}")
        print(f"Category: {article.get('category', 'Unknown')}")
        print(f"Summary: {article['summary']}")

        print("-" * 70)
