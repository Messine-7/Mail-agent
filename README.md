# Mail agent

Agent qui trie la boîte **Outlook personnelle** : les mails sans importance (newsletters, promotions, notifications automatiques, sondages…) quittent la boîte de réception pour un dossier dédié, **« Peu important »**. Le classement est fait par un **LLM local** (Gemma 4 via Ollama) : le contenu des mails ne part chez aucun fournisseur d'IA.

```mermaid
flowchart LR
  O["Outlook.com<br/>boîte de réception"] -- "Microsoft Graph<br/>(expéditeur, objet, extrait, en-têtes)" --> A["mail_agent<br/>(laptop)"]
  A -- "API compatible OpenAI<br/>via Tailscale" --> L["Ollama · gemma4:12b<br/>(PC fixe, GPU)"]
  L -- "important / peu_important<br/>+ confiance + raison" --> A
  A -- "move" --> F["dossier<br/>« Peu important »"]
```

## Principes

- **Prudence d'abord** : dans le doute, le mail reste dans la boîte. Un mail n'est déplacé que si le LLM le juge `peu_important` avec une confiance ≥ `MIN_CONFIDENCE` (0,75 par défaut). Toute erreur (réseau, JSON invalide) laisse le mail en place.
- **Jamais déplacés** : les mails marqués d'un drapeau et ceux des expéditeurs listés dans `VIP_SENDERS` (adresses ou domaines). Ils ne passent même pas par le LLM.
- **Simulation par défaut** : `run` affiche ce qu'il ferait ; seul `run --apply` déplace.
- **Traçabilité** : chaque décision est ajoutée à `data/decisions.csv` (expéditeur, objet, catégorie, confiance, raison, action). Les mails déjà classés sont mémorisés dans `data/traites.json` pour ne pas les repasser au LLM.
- **Même système LLM que les autres projets** : Ollama tourne sur le PC fixe (GPU) et est relayé dans le tailnet par `tailscale serve --https=11434` ; l'agent l'appelle par `https://<machine>.<tailnet>.ts.net:11434/v1`, avec `reasoning_effort: "none"` (sans ce réglage, Gemma 4 consomme ses tokens en raisonnement et répond vide).

## Prérequis

- Python 3.11+
- Ollama joignable avec `gemma4:12b` (`ollama pull gemma4:12b` sur le PC fixe)
- Une application enregistrée dans Microsoft Entra pour lire la boîte par Microsoft Graph (une seule fois, voir ci-dessous)

### Enregistrer l'application Microsoft (une fois)

1. Aller sur <https://entra.microsoft.com> → **Applications** → **Inscriptions d'applications** → **Nouvelle inscription**.
   - Nom : `Mail agent`
   - Types de comptes : **Comptes Microsoft personnels uniquement**
   - URI de redirection : aucune
2. Dans l'application : **Authentification** → **Paramètres avancés** → **Autoriser les flux de clients publics** = **Oui** → Enregistrer.
3. **Autorisations d'API** → Ajouter → Microsoft Graph → **Autorisations déléguées** → `Mail.ReadWrite` (et `offline_access`, `User.Read`).
4. Copier l'**ID d'application (client)** dans `MS_CLIENT_ID` du `.env`.

> Avec un compte personnel, Entra peut demander de créer d'abord un annuaire (tenant) gratuit, par exemple en ouvrant un compte Azure gratuit. Aucun secret client n'est nécessaire : la connexion se fait par « device code ».

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (source .venv/bin/activate ailleurs)
pip install -e .
cp .env.example .env              # puis renseigner LLM_BASE_URL et MS_CLIENT_ID
```

Avec [uv](https://docs.astral.sh/uv/) : `uv sync` puis préfixer les commandes par `uv run`.

## Utilisation

```bash
python -m mail_agent check                 # teste le LLM puis la connexion Outlook
python -m mail_agent run                   # simulation sur les 7 derniers jours
python -m mail_agent run --days 30 --limit 200
python -m mail_agent run --apply           # déplace vraiment
```

Au premier lancement, un code s'affiche : le saisir sur <https://microsoft.com/devicelogin> et se connecter avec le compte Outlook. Le jeton est gardé dans `.cache/msal_token.json` et renouvelé ensuite sans intervention.

Exemple de sortie :

```
[à déplacer] 0.95 news@exemple-boutique.fr             | -30 % sur toute la collection ce week-end
             ↳ Promotion commerciale envoyée en masse.
[  gardé   ] 0.90 noreply@banque.fr                    | Votre relevé de novembre est disponible
             ↳ Information bancaire.
```

## Configuration (`.env`)

| Variable | Défaut | Rôle |
|---|---|---|
| `LLM_BASE_URL` | — | Serveur compatible OpenAI (Ollama), ex. `https://<machine>.<tailnet>.ts.net:11434/v1` |
| `LLM_MODEL` | `gemma4:12b` | Modèle de classement |
| `MS_CLIENT_ID` | — | ID de l'application Entra |
| `MS_AUTHORITY` | `https://login.microsoftonline.com/consumers` | Comptes Microsoft personnels |
| `TARGET_FOLDER` | `Peu important` | Dossier de destination (créé s'il manque) |
| `LOOKBACK_DAYS` | `7` | Fenêtre examinée |
| `MAX_MESSAGES` | `100` | Plafond de mails par passage |
| `MIN_CONFIDENCE` | `0.75` | Confiance minimale pour déplacer |
| `VIP_SENDERS` | vide | Adresses ou domaines jamais déplacés, séparés par des virgules |

## Structure

```
mail_agent/
  __main__.py    # CLI : check, run [--apply]
  config.py      # lecture du .env
  outlook.py     # Microsoft Graph : connexion device code, lecture, création de dossier, déplacement
  classifier.py  # prompt et appel au LLM, analyse de la réponse JSON
data/            # décisions et mails traités (non versionné)
.cache/          # jeton Microsoft (non versionné)
```

## Pistes

- [ ] Premier passage en simulation et réglage du prompt / de `MIN_CONFIDENCE` sur la vraie boîte
- [ ] Exécution planifiée (Planificateur de tâches Windows, toutes les 15 min : `python -m mail_agent run --apply`)
- [ ] Apprendre des corrections : un mail remis à la main dans la boîte de réception → expéditeur ajouté aux VIP
- [ ] Résumé quotidien des mails déplacés
