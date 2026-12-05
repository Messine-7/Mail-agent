"""Point d'entrée : python -m mail_agent [check | run [--apply]]."""

import argparse
import csv
import json
import sys
import time
from datetime import datetime

from .classifier import Classifier
from .config import CACHE_DIR, DATA_DIR, Config, load_config
from .outlook import Outlook

STATE_FILE = DATA_DIR / "traites.json"  # internetMessageId des mails déjà classés
DECISIONS_FILE = DATA_DIR / "decisions.csv"


def _outlook(cfg: Config) -> Outlook:
    return Outlook(cfg.ms_client_id, cfg.ms_authority, CACHE_DIR / "msal_token.json")


def _sender(message: dict) -> str:
    return ((message.get("from") or {}).get("emailAddress") or {}).get("address", "").lower()


def _is_vip(address: str, vip: tuple[str, ...]) -> bool:
    domain = address.rsplit("@", 1)[-1]
    return any(address == v or domain == v or domain.endswith("." + v) for v in vip)


def _load_state() -> set[str]:
    if STATE_FILE.exists():
        return set(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    return set()


def _save_state(done: set[str]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(sorted(done), indent=0), encoding="utf-8")


def _log_decision(row: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    new = not DECISIONS_FILE.exists()
    with DECISIONS_FILE.open("a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(row), delimiter=";")
        if new:
            writer.writeheader()
        writer.writerow(row)


def cmd_check(cfg: Config) -> int:
    print(f"LLM : {cfg.llm_base_url} ({cfg.llm_model})")
    t0 = time.perf_counter()
    try:
        reply = Classifier(cfg.llm_base_url, cfg.llm_model).ask(
            "Réponds uniquement par le mot OK.", max_tokens=10, json_mode=False, system=None
        )
        print(f"  [OK] réponse en {time.perf_counter() - t0:.1f} s : {reply.strip()!r}")
    except Exception as e:
        print(f"  [ERREUR] {type(e).__name__}: {e}")
        return 1
    print("Outlook :")
    outlook = _outlook(cfg)
    print(f"  [OK] connecté : {outlook.me()}")
    exists = outlook.folder_id(cfg.target_folder, create=False)
    print(f"  Dossier « {cfg.target_folder} » : {'présent' if exists else 'absent (créé au premier --apply)'}")
    return 0


def cmd_run(cfg: Config, apply: bool, days: int, limit: int, reprocess: bool) -> int:
    outlook = _outlook(cfg)
    classifier = Classifier(cfg.llm_base_url, cfg.llm_model)
    folder = outlook.folder_id(cfg.target_folder, create=True) if apply else None
    done = set() if reprocess else _load_state()

    messages = outlook.inbox_messages(days, limit)
    todo = [m for m in messages if m.get("internetMessageId", m["id"]) not in done]
    mode = "APPLICATION" if apply else "SIMULATION (rien n'est déplacé, ajouter --apply)"
    print(f"{len(messages)} mails sur {days} j, {len(todo)} à classer — {mode}\n")

    moved = 0
    for m in todo:
        key = m.get("internetMessageId", m["id"])
        address = _sender(m)
        subject = (m.get("subject") or "(sans objet)")[:70]

        if (m.get("flag") or {}).get("flagStatus") == "flagged":
            categorie, confiance, raison = "important", 1.0, "mail marqué d'un drapeau"
        elif _is_vip(address, cfg.vip_senders):
            categorie, confiance, raison = "important", 1.0, "expéditeur dans VIP_SENDERS"
        else:
            v = classifier.classify(m)
            categorie, confiance, raison = v.categorie, v.confiance, v.raison

        to_move = categorie == "peu_important" and confiance >= cfg.min_confidence
        action = "déplacé" if (to_move and apply) else ("à déplacer" if to_move else "gardé")
        if to_move and apply:
            outlook.move(m["id"], folder)
            moved += 1
        print(f"[{action:^10}] {confiance:.2f} {address[:35]:<35} | {subject}\n{'':13}↳ {raison}")

        _log_decision(
            {
                "date_traitement": datetime.now().isoformat(timespec="seconds"),
                "recu": m.get("receivedDateTime", ""),
                "expediteur": address,
                "objet": m.get("subject") or "",
                "categorie": categorie,
                "confiance": f"{confiance:.2f}",
                "raison": raison,
                "action": action if apply else f"simulation : {action}",
            }
        )
        if apply and not raison.startswith("erreur de classement"):
            done.add(key)

    if apply:
        _save_state(done)
    print(f"\nTerminé : {moved} déplacé(s) vers « {cfg.target_folder} ». Journal : {DECISIONS_FILE}")
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="mail_agent", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="vérifie le LLM et la connexion Outlook")
    run = sub.add_parser("run", help="classe les mails récents de la boîte de réception")
    run.add_argument("--apply", action="store_true", help="déplace vraiment les mails")
    run.add_argument("--days", type=int, help="fenêtre en jours (défaut : LOOKBACK_DAYS)")
    run.add_argument("--limit", type=int, help="nombre max de mails (défaut : MAX_MESSAGES)")
    run.add_argument("--reprocess", action="store_true", help="ignore la liste des mails déjà traités")
    args = parser.parse_args()

    cfg = load_config()
    if args.cmd == "check":
        return cmd_check(cfg)
    return cmd_run(
        cfg,
        apply=args.apply,
        days=args.days or cfg.lookback_days,
        limit=args.limit or cfg.max_messages,
        reprocess=args.reprocess,
    )


if __name__ == "__main__":
    sys.exit(main())
