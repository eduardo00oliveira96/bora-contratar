import json
import os
import time
import threading
import hashlib
from pathlib import Path

# NOTA: _tracker é um cache em memória por processo. Sob Gunicorn com mais de
# um worker, cada worker tem seu próprio _tracker e o arquivo em disco é o
# único estado compartilhado entre eles — não há lock entre processos, só
# entre threads do mesmo processo (_lock). Para múltiplos workers ser
# confiável de verdade, isso precisaria de um backend compartilhado (ex.:
# Redis), não apenas um arquivo local.
BLOCK_SCHEDULE = [5, 10, 20, 40, 80]
MAX_ROUNDS = 5
BAN_SECONDS = 24 * 3600  # depois de 5 rodadas de falhas, a chave fica 24 h sem poder tentar
ATTEMPTS_PER_ROUND = 5
ATTEMPTS_PER_ROUND_IP = 25  # um IP pode ser a empresa inteira (NAT); cada conta segue limitada a 5 pelo e-mail
PERSISTENCE_FILE = Path(__file__).resolve().parent.parent / "data" / "login_tracker.json"

_lock = threading.Lock()
_tracker = {}


def _hash_chave(chave):
    """Hash da chave de bloqueio (ex.: "ip:1.2.3.4" ou "email:x@y.com").

    O chamador monta a chave; o tracker não sabe (nem precisa saber) se é IP,
    e-mail ou usuário.
    """
    return hashlib.sha256(chave.encode()).hexdigest()[:16]


def _por_rodada(chave):
    return ATTEMPTS_PER_ROUND_IP if chave.startswith("ip:") else ATTEMPTS_PER_ROUND


def _load_locked():
    """Recarrega _tracker do disco. Deve ser chamada com _lock já adquirido."""
    global _tracker
    try:
        if PERSISTENCE_FILE.exists():
            with open(PERSISTENCE_FILE) as f:
                _tracker = json.load(f)
    except Exception:
        _tracker = {}


def _save_locked():
    """Persiste _tracker no disco de forma atômica. Deve ser chamada com _lock já adquirido."""
    PERSISTENCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = PERSISTENCE_FILE.with_suffix(".tmp")
    with open(tmp_path, "w") as f:
        json.dump(_tracker, f)
    os.replace(tmp_path, PERSISTENCE_FILE)


def _clean_expired(state):
    """Remove falhas com mais de 3 horas (bem acima do maior bloqueio de 80min)."""
    cutoff = time.time() - 3 * 3600
    state["failures"] = [t for t in state["failures"] if t > cutoff]


def get_block_status(chave):
    chave_hash = _hash_chave(chave)
    with _lock:
        _load_locked()
        state = _tracker.get(chave_hash)
        if not state:
            return {"blocked": False, "remaining_minutes": 0}

        agora = time.time()
        banido_ate = state.get("banned_until", 0)
        if banido_ate > agora:
            return {"blocked": True, "remaining_minutes": int((banido_ate - agora) / 60) + 1}

        _clean_expired(state)

        failures = state["failures"]
        por_rodada = _por_rodada(chave)
        round_num = len(failures) // por_rodada

        if round_num >= MAX_ROUNDS:
            state["banned_until"] = agora + BAN_SECONDS
            _save_locked()
            return {"blocked": True, "remaining_minutes": BAN_SECONDS // 60}

        if len(failures) % por_rodada == 0 and len(failures) > 0:
            last_fail = failures[-1]
            block_minutes = BLOCK_SCHEDULE[round_num - 1]
            elapsed = (agora - last_fail) / 60
            if elapsed < block_minutes:
                remaining = int(block_minutes - elapsed) + 1
                return {"blocked": True, "remaining_minutes": remaining}

        return {"blocked": False, "remaining_minutes": 0}


def _podar():
    """Tira do arquivo as chaves sem falhas recentes e sem bloqueio ativo, para ele não crescer sem fim."""
    agora = time.time()
    for chave in list(_tracker):
        estado = _tracker[chave]
        _clean_expired(estado)
        if not estado["failures"] and estado.get("banned_until", 0) <= agora:
            del _tracker[chave]


def register_failure(chave):
    chave_hash = _hash_chave(chave)
    with _lock:
        _load_locked()
        if chave_hash not in _tracker:
            _tracker[chave_hash] = {"failures": [], "banned_until": 0}

        state = _tracker[chave_hash]
        _clean_expired(state)
        state["failures"].append(time.time())

        if len(state["failures"]) // _por_rodada(chave) >= MAX_ROUNDS:
            state["banned_until"] = time.time() + BAN_SECONDS

        _podar()
        _save_locked()


def register_success(chave):
    chave_hash = _hash_chave(chave)
    with _lock:
        _load_locked()
        _tracker.pop(chave_hash, None)
        _save_locked()
