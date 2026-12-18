# Parcours d'apprentissage

Branche `apprentissage` : le code applicatif est écrit par moi, étape par étape.
La branche `main` contient une version complète : c'est le **corrigé**, à ne consulter qu'après avoir fini une étape.

Déjà en place (plomberie, pas d'intérêt pédagogique) : `pyproject.toml`, `.env` / `.env.example`, `.gitignore`, `mail_agent/config.py` (`load_config()` renvoie un objet `Config`).

Chaque étape se termine par quelque chose qu'on peut lancer et voir marcher.

## Partie A — Le LLM (testable tout de suite, sans Outlook)

- [x] **1. Parler à Ollama.** Envoyer une question à `gemma4:12b` par l'API compatible OpenAI (`POST {LLM_BASE_URL}/chat/completions` avec `requests`) et afficher la réponse.
  *Notions : format `messages` (rôles `system` / `user`), `reasoning_effort: "none"`, timeout, codes d'erreur HTTP.*
- [ ] **2. Classer un mail.** *(En pause depuis le 2026-12-09 : un premier classement en un mot fonctionne sur des `.eml` avec `get_body()` ; reste le JSON `{categorie, confiance, raison}` et sa validation, à reprendre sur les vrais champs Graph après l'étape 4.)* Écrire le prompt de tri ; obtenir un JSON `{categorie, confiance, raison}` ; le valider (valeurs inattendues, JSON cassé) ; tester sur des mails fictifs, dont un qui tente une injection.
  *Notions : prompt système, `response_format`, sortie d'un LLM = donnée non fiable, « dans le doute, on ne bouge rien ».*

## Partie B — Outlook (nécessite `MS_CLIENT_ID`, voir README)

- [x] **3. Se connecter.** Authentification par « device code » avec `msal`, cache du jeton dans `.cache/`, puis `GET /me` pour afficher son adresse.
  *Notions : OAuth 2, jeton d'accès / refresh token, scopes.*
- [ ] **4. Lire la boîte de réception.** Lister les mails récents avec les seuls champs utiles (expéditeur, objet, extrait, drapeau, en-têtes).
  *Notions : API REST Graph, `$select` / `$filter` / `$top`, pagination.*
- [ ] **5. Déplacer un mail.** Trouver ou créer le dossier « Peu important », y déplacer un mail de test.
  *Notions : `POST /messages/{id}/move`, `id` vs `internetMessageId`.*

## Partie C — L'agent

- [ ] **6. Assembler.** Commandes `check`, `run` (simulation) et `run --apply` ; VIP et mails avec drapeau jamais déplacés ; seuil de confiance ; journal `data/decisions.csv` ; mails déjà traités mémorisés.
  *Notions : `argparse`, idempotence, traçabilité.*
- [ ] **7. Essai réel et réglages.** Simulation sur 30 jours, relecture du journal, ajustement du prompt et du seuil.
- [ ] **8. Automatiser.** Planificateur de tâches Windows toutes les 15 min.
