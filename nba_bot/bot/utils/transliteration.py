"""Text normalization and transliteration utilities."""
import re
import unicodedata
from typing import Final

# Popular Cyrillic to English NBA basketball mappings (superstars, common terms)
POPULAR_CYRILLIC_NAMES: Final[dict[str, str]] = {
    # Superstars & common search terms
    "леброн": "lebron",
    "джеймс": "james",
    "карри": "curry",
    "стефен": "stephen",
    "стеф": "stephen",
    "джордан": "jordan",
    "майкл": "michael",
    "дончич": "doncic",
    "лука": "luka",
    "йокич": "jokic",
    "никола": "nikola",
    "яннис": "giannis",
    "янис": "giannis",
    "адетокунбо": "antetokounmpo",
    "антетокунмпо": "antetokounmpo",
    "адетокумбо": "antetokounmpo",
    "коби": "kobe",
    "брайант": "bryant",
    "дюрант": "durant",
    "кевин": "kevin",
    "шакил": "shaquille",
    "онил": "o'neal",
    "о'нил": "o'neal",
    "харден": "harden",
    "ирвинг": "irving",
    "кайри": "kyrie",
    "тейтум": "tatum",
    "батлер": "butler",
    "баттлер": "butler",
    "джимми": "jimmy",
    "уэстбрук": "westbrook",
    "вестбрук": "westbrook",
    "расселл": "russell",
    "рассел": "russell",
    "эмбиид": "embiid",
    "джоэль": "joel",
    "джоэл": "joel",
    "вембаньяма": "wembanyama",
    "виктор": "victor",
    "букер": "booker",
    "девин": "devin",
    "дейвис": "davis",
    "дэвис": "davis",
    "энтони": "anthony",
    "митчелл": "mitchell",
    "донован": "donovan",
    "пол": "paul",
    "крис": "chris",
    "морант": "morant",
    "джа": "ja",
    "брансон": "brunson",
    "джейлен": "jalen",
    "эдуардс": "edwards",
    "эдвардс": "edwards",
    "адебайо": "adebayo",
    "бэм": "bam",
    "сабонис": "sabonis",
    "домантас": "domantas",
    "сиакам": "siakam",
    "паскаль": "pascal",
    "макси": "maxey",
    "тайриз": "tyrese",
    "халибертон": "haliburton",
    "газоль": "gasol",
    "пау": "pau",
    "марк": "marc",
    "пиппен": "pippen",
    "скотти": "scottie",
    "родман": "rodman",
    "дени": "deni",
    "авдия": "avdija",
    "портзингис": "porzingis",
    "кристапс": "kristaps",
    "холмгрен": "holmgren",
    "чет": "chet",
    "уокер": "walker",
    "кемба": "kemba",
    "гарнетт": "garnett",
    "новицки": "nowitzki",
    "дирк": "dirk",
    "нэш": "nash",
    "стив": "steve",
    "айверсон": "iverson",
    "аллен": "allen",
    "баркли": "barkley",
    "чарльз": "charles",
    "мэлоун": "malone",
    "карл": "karl",
    "стоктон": "stockton",
    "джон": "john",
    "мэджик": "magic",
    "джонсон": "johnson",
    "берд": "bird",
    "ларри": "larry",
    "чемберлен": "chamberlain",
    "уилт": "wilt",
    "джаббар": "abdul-jabbar",
    "карим": "kareem",
    "яо": "yao",
    "мин": "ming",
}

# Phonetic character mapping for Russian alphabet into Latin
CYRILLIC_TO_LATIN: Final[dict[str, str]] = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya'
}


def normalize_diacritics(text: str) -> str:
    """Strip diacritics and accents from a string (e.g. 'Dončić' -> 'Doncic').

    Args:
        text: Input string with potential diacritical marks.

    Returns:
        Decomposed ASCII-normalized string.
    """
    if not text:
        return ""
    nfkd = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in nfkd if not unicodedata.combining(c))


def has_cyrillic(text: str) -> bool:
    """Check if string contains any Cyrillic characters."""
    return any('\u0400' <= char <= '\u04FF' for char in text)


def transliterate_cyrillic(text: str) -> str:
    """Translate Cyrillic input into Latin equivalent using dictionary and phonetics.

    Args:
        text: Raw user search string in Cyrillic or mixed.

    Returns:
        Latin-transliterated representation of the input.
    """
    if not text:
        return ""

    clean_text = text.lower().strip()
    words = re.findall(r"[\w']+", clean_text)
    if not words:
        return text.strip()

    translated_words: list[str] = []
    for word in words:
        if word in POPULAR_CYRILLIC_NAMES:
            translated_words.append(POPULAR_CYRILLIC_NAMES[word])
        else:
            trans = ''.join(CYRILLIC_TO_LATIN.get(ch, ch) for ch in word)
            translated_words.append(trans)

    return ' '.join(translated_words)
