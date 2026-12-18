# Connexion à Outlook par Microsoft Graph (OAuth 2, « device code »)
from mail_agent.config import load_config, CACHE_DIR
import msal
import requests
import json

config = load_config()

MS_CLIENT_ID = config.ms_client_id
MS_AUTHORITY = config.ms_authority
# Cache des jetons en mémoire : msal le remplit, on le sauvegarde dans CACHE_JSON
TOKEN_CACHE = msal.SerializableTokenCache()
CACHE_JSON = CACHE_DIR / "msal_token.json"

# Application « publique » : pas de secret client, c'est l'utilisateur qui se connecte
APP =  msal.PublicClientApplication(MS_CLIENT_ID, authority= MS_AUTHORITY, token_cache= TOKEN_CACHE)

# Renvoie un jeton d'accès : depuis le cache si possible, sinon en demandant un code
def get_tocken() :

    RESULT = None

    # 1. Essayer le cache : fichier -> texte -> objet msal
    if CACHE_JSON.is_file() :
        TOKEN= CACHE_JSON.read_text()
        TOKEN_CACHE.deserialize(TOKEN)
        ACCOUNT= APP.get_accounts()

        if ACCOUNT :
            CHOSEN= ACCOUNT[0]
            # Sans intervention : msal renouvelle le jeton expiré, ou renvoie None s'il n'y arrive pas
            RESULT= APP.acquire_token_silent(scopes= ['Mail.ReadWrite','User.Read'], account= CHOSEN)

    # 2. Rien d'utilisable dans le cache : connexion par code à saisir dans le navigateur
    if not RESULT:   
        FLOW = APP.initiate_device_flow(scopes= ['Mail.ReadWrite','User.Read'])

        if "user_code" not in FLOW:
            raise ValueError(
                "Fail to create device flow. Err: %s" % json.dumps(FLOW, indent=4))
        else :
            # Affiche l'adresse à ouvrir et le code à saisir
            print(FLOW['message'])

        # Attend que l'utilisateur ait validé le code (ou qu'il expire)
        RESULT = APP.acquire_token_by_device_flow(FLOW)

    # 3. En cas d'échec, msal renvoie un dictionnaire d'erreur sans access_token
    if "access_token" not in RESULT :
        raise ValueError(
            "Fail to catch token. Err: %s" % json.dumps(RESULT, indent=4))

    else :
        ACCES_TOKEN = RESULT["access_token"]
        # Sauvegarde pour ne pas redemander de code au prochain lancement
        CACHE_DIR.mkdir(exist_ok=True)
        CACHE_JSON.write_text(TOKEN_CACHE.serialize()) 

    return   ACCES_TOKEN


# Test manuel : affiche le nom et l'adresse du compte connecté
if __name__ == "__main__" :
    
    ACCES_TOKEN = get_tocken()
    # Le jeton accompagne chaque appel à Graph
    headers = {'Authorization': f'Bearer {ACCES_TOKEN}'}
    response = requests.get("https://graph.microsoft.com/v1.0/me", headers =  headers, timeout=60)
    # Lève une exception si Graph répond par une erreur HTTP (4xx ou 5xx)
    response.raise_for_status()

    response_json = response.json()

    print(response_json["displayName"], "\n", response_json["userPrincipalName"])

