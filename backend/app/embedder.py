"""Deterministic 256-d L2-normalized local embedder for Spanish regulatory text."""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata

EMBEDDING_DIM = 256
HASH_DIM = 224  # Indices 0..223: signed n-gram feature hashing; 224..255: domain concepts
CONCEPT_WEIGHT = 2.5

# 32 domain-concept synonym buckets mapped onto indices 224..255.
DOMAIN_CONCEPTS: tuple[tuple[str, ...], ...] = (
    # 0: Previsión / imposiciones
    (
        "imposicion", "imposiciones", "cotizacion", "cotizaciones", "previsional",
        "previsionales", "afp", "fonasa", "isapre", "previred", "ley bustos", "dnp",
    ),
    # 1: Subcontratación / mandante
    (
        "subcontratacion", "subcontratista", "contratista", "empresa principal",
        "mandante", "solidaria", "subsidiaria", "faena", "terceros",
    ),
    # 2: Certificación F30-1 y retención
    (
        "f30", "f30-1", "certificado", "acreditacion", "acreditar", "retencion",
        "retener", "estado de pago", "subrogacion",
    ),
    # 3: Término de contrato / despido / finiquito
    (
        "despido", "desvinculacion", "desvinculado", "finiquito", "indemnizacion",
        "termino", "causal", "necesidades de la empresa", "nulidad del despido",
    ),
    # 4: Jornada laboral / 40 horas
    (
        "jornada", "40 horas", "45 horas", "horas extras", "extraordinarias",
        "sobretiempo", "horario", "asistencia", "art 22", "articulo 22",
    ),
    # 5: Teletrabajo y desconexión
    (
        "teletrabajo", "remoto", "trabajo a distancia", "domicilio", "desconexion",
        "home office", "12 horas",
    ),
    # 6: Acoso y violencia laboral (Ley Karin)
    (
        "acoso", "ley karin", "violencia", "hostigamiento", "maltrato",
        "resguardo", "reglamento interno", "investigacion", "denuncia",
    ),
    # 7: Seguridad ocupacional / higiene / EPP
    (
        "accidente", "epp", "proteccion personal", "riesgo", "riesgos", "higiene",
        "ds 594", "sanitaria", "mutual", "ley 16744", "silice", "ruido",
    ),
    # 8: Ciberseguridad / CSIRT / ANCI
    (
        "ciberseguridad", "ciberataque", "incidente", "ransomware", "hackeo",
        "intrusion", "csirt", "anci", "infraestructura critica", "servicios esenciales",
    ),
    # 9: Datos personales / privacidad / ARCO
    (
        "datos personales", "privacidad", "consentimiento", "arco", "portabilidad",
        "tratamiento de datos", "titular", "filtracion", "brecha", "ley 21719",
    ),
    # 10: Multas y sanciones
    ("multa", "multas", "sancion", "sanciones", "infraccion", "utm", "fiscalizacion"),
    # 11: Plazos y días
    ("plazo", "dias habiles", "dias corridos", "horas", "mensual", "oportunamente"),
    # 12: Remuneraciones y sueldos
    ("remuneracion", "remuneraciones", "sueldo", "liquidacion", "haberes", "pago"),
    # 13: Dirección del Trabajo e inspección
    ("direccion del trabajo", "inspeccion del trabajo", "mi dt", "claveunica"),
    # 14: Salud y seguridad física
    ("agua potable", "evacuacion", "ventilacion", "iluminacion", "minsal"),
    # 15: Responsabilidad legal
    ("responsable", "responsabilidad", "obligacion", "obligaciones", "deber"),
)

_TOKEN_RE = re.compile(r"[a-z0-9\-]+")


def normalize_text(raw: str) -> str:
    """Lowercase and strip Spanish diacritics for consistent lexical/semantic matching."""
    decomposed = unicodedata.normalize("NFKD", raw.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def tokenize(raw: str) -> list[str]:
    """Extract normalized alphanumeric/hyphenated tokens."""
    return _TOKEN_RE.findall(normalize_text(raw))


def _hash_feature(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    raw_int = int.from_bytes(digest, "little")
    bucket = raw_int % HASH_DIM
    sign = 1.0 if ((raw_int >> 63) & 1) == 0 else -1.0
    return bucket, sign


def embed_text(raw: str) -> list[float]:
    """Generate a deterministic 256-dimensional L2-normalized embedding vector."""
    vec = [0.0] * EMBEDDING_DIM
    normalized = normalize_text(raw)
    tokens = _TOKEN_RE.findall(normalized)

    if not tokens:
        return vec

    # Word unigrams (weight 1.0) and bigrams (weight 0.8)
    for idx, tok in enumerate(tokens):
        bucket, sign = _hash_feature(f"w:{tok}")
        vec[bucket] += sign * 1.0

        if len(tok) >= 4:
            for n in (3, 4):
                for pos in range(len(tok) - n + 1):
                    gram = tok[pos : pos + n]
                    gb, gs = _hash_feature(f"g{n}:{gram}")
                    vec[gb] += gs * 0.25

        if idx + 1 < len(tokens):
            bg_bucket, bg_sign = _hash_feature(f"bi:{tok}_{tokens[idx + 1]}")
            vec[bg_bucket] += bg_sign * 0.8

    # Domain concept projections (indices 224..239+)
    token_set = set(tokens)
    for concept_idx, terms in enumerate(DOMAIN_CONCEPTS):
        axis = HASH_DIM + concept_idx
        if axis >= EMBEDDING_DIM:
            break
        hits = 0
        for term in terms:
            if " " in term:
                if term in normalized:
                    hits += 1
            elif term in token_set:
                hits += 1
        if hits > 0:
            vec[axis] += CONCEPT_WEIGHT * math.sqrt(float(hits))

    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [round(v / norm, 6) for v in vec]
