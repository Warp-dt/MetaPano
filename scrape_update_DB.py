import os
import subprocess
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
import requests as req
import json
from pathlib import Path
import re

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import tempfile

from PanoDB_link import engine

load_dotenv()
HEADER_NAME = os.getenv('HEADER_NAME')
HEADER_VALUE = os.getenv('HEADER_VALUE')


################################################################
# SCRAPING
################################################################

DOFUSBOOK_URL={
    "Dofus Touch"   : "https://touch.dofusbook.net"
    ,"Dofus 3"      : "https://www.dofusbook.net"
    ,"Dofus Retro"  : "https://retro.dofusbook.net"
}
DB_JEU_SHORT={
    "Dofus Touch"   : "touch"
    ,"Dofus 3"      : "dofus"
    ,"Dofus Retro"  : "retro"
}
DB_JEU_LETTRE={
    "Dofus Touch"   : "t"
    ,"Dofus 3"      : "d"
    ,"Dofus Retro"  : "r"
}

FR_KEYS=['Lvl','PA', 'PM', 'PO', 'Initiative', 'Critique', 'Invocation', 'Soin', 'Vitalité', 'Sagesse', 'Force', 'Intelligence', 'Chance', 'Agilité', 'Puissance', 'Fuite', 'Esq. PA', 'Esq. PM', 'Pods', 'Tacle', 'Ret. PA', 'Ret. PM',  'Do Critique', '% Ré Air', '% Ré Feu', 'Do Eau', 'Do Terre', 'Do Neutre', '% Ré Terre', 'Prospection', 'Do Feu', 'Do Air', 'Do Poussée', 'Ré Neutre', '% Ré Neutre', 'Ré Terre', 'Ré Feu', 'Ré Eau', '% Ré Eau', 'Ré Air', 'Ré Critique', 'Ré Poussée', "Do"]
EN_KEYS=['Lvl','AP', 'MP', 'Range', 'Initiative', 'Critical', 'Summon', 'Heal', 'Vitality', 'Wisdom', 'Strength', 'Intelligence', 'Chance', 'Agility', 'Power', 'Dodge', 'AP Res.', 'MP Res.', 'Pods', 'Lock', 'AP Red', 'MP Red',  'Da Critical', '% Re Air', '% Re Fire', 'Da Water', 'Da Earth', 'Da Neutral', '% Re Earth', 'Prospecting', 'Da Fire', 'Da Air', 'Da Pushback', 'Re Neutral', '% Re Neutral', 'Re Earth', 'Re Fire', 'Re Water', '% Re Water', 'Re Air', 'Re Critical', 'Re Pushback', "Da"]
ES_KEYS=['Lvl','PA', 'PM', 'AL', 'Iniciativa', 'Crítico', 'Invocación', 'Cura', 'Vitalidad', 'Sabiduría', 'Fuerza', 'Inteligencia', 'Suerte', 'Agilidad', 'Potencia', 'Huida', 'Esq. PA', 'Esq. PM', 'Pods', 'Placaje', 'Ret. PA', 'Ret. PM',  'Da Crítico', '% Re Aire', '% Re Fuego', 'Da Agua', 'Da Tierra', 'Da Neutro', '% Re Tierra', 'Prospección', 'Da Fuego', 'Da Aire', 'Da Empuje', 'Re Neutro', '% Re Neutro', 'Re Tierra', 'Re Fuego', 'Re Agua', '% Re Agua', 'Re Aire', 'Re Crítico', 'Re Empuje', "Da"]

ALIASES=dict()
for i in range(len(FR_KEYS)):
    ALIASES[EN_KEYS[i]]=FR_KEYS[i]
    ALIASES[FR_KEYS[i]]=FR_KEYS[i]
    ALIASES[ES_KEYS[i]]=FR_KEYS[i]

TRAD_DB_STATS={
    # stats du perso
    'scroll_vi': 'Vitalité',
    'scroll_sa': 'Sagesse',
    'scroll_fo': 'Force',
    'scroll_in': 'Intelligence',
    'scroll_ch': 'Chance',
    'scroll_ag': 'Agilité',
    'base_vi': 'Vitalité',
    'base_sa': 'Sagesse',
    'base_fo': 'Force',
    'base_in': 'Intelligence',
    'base_ch': 'Chance',
    'base_ag': 'Agilité',

    #fm global
    'pa': "PA",
    'pm': "PM",
    'po': "PO",
    'vi': "Vitalité",
    'sa': "Sagesse",
    'fo': "Force",
    'in': "Intelligence",
    'ch': "Chance",
    'ag': "Agilité",
    'pu': "Puissance",
    'ii': "Initiative",
    'cc': "Critique",
    'ic': "Invocation",
    'so': "Soin",
    'pp': "Prospection",
    'fu': "Fuite",
    'ta': "Tacle",
    'dmg': "Do",
    'dnf': "Do Neutre",
    'dtf': "Do Terre",
    'dff': "Do Feu",
    'def': "Do Eau",
    'daf': "Do Air",
    'dc': "Do Critique",
    'dp': "Do Poussée",
    'dw': "non attribué",
    'ds': "non attribué",
    'dm': "non attribué",
    'dd': "non attribué",
    'deg': "non attribué",
    'rn': "Ré Neutre",
    'rt': "Ré Terre",
    'rf': "Ré Feu",
    're': "Ré Eau",
    'ra': "Ré Air",
    'rnp': "% Ré Neutre",
    'rtp': "% Ré Terre",
    'rfp': "% Ré Feu",
    'rep': "% Ré Eau",
    'rap': "% Ré Air",
    'rc': "Ré Critique",
    'rp': "Ré Poussée",
    'rm': "non attribué",
    'rd': "non attribué",
    'rw': "non attribué",
    'epa': "Esq. PA",
    'epm': "Esq. PM",
    'rpa': "Ret. PA",
    'rpm': "Ret. PM",
    'pd': "Pods",
    'pi': "non attribué",
    'pip': "non attribué",
    'rv': "non attribué",
}   

#lors d'une maj du site on est passé des tags comme dans elt_filtre à directement des nombres, il faut donc adapter le dict 
raw_elt_tags_to_id={
    1 : 1, #terre
    2 : 2, #feu
    3 : 3, #eau 
    4 : 4, #air
    5 : 8, #pp
    6 : 22, #po
    7 : 7, #ini
    8 : 6, #crit
    9 : 21, #invo
    10 : 20, #soin
    11 : 9, #sagesse
    12 : 10, #pods
    13 : 19, #tank
    14 : 11, #PvP
    15 : 12, #PvM
    16 : 13, #ret pa
    17 : 14, #ret pm
    18 : 15, #esq pa
    19 : 16, #esq pm
    20 : 17, #re pou
    21 : 18, #re cri
    22 : 5, #dopou
}
elt_filtre={
    "terre" : "ter"
    ,"feu" : "feu"
    ,"eau" : "eau"
    ,"air" : "air"
    ,"dopou" : "dp"
    ,"cc" : "cc"
    ,"initiative" : "ii"
    ,"pp" : "pp"
    ,"sagesse" : "sa"
    ,"pods" : "pd"
    ,'pvp' : 'pvp'
    ,'pvm' : 'pvm'
    ,'retrait pa' : 'rpa'
    ,'retrait pm' : 'rpm'
    ,'esquive pa' : 'epa'
    ,'esquive pm' : 'epm'
    ,'repou' :'rp'
    ,'recri' : 'rc'
    ,'tank' : 'tank'
    ,'soin' : 'so'
    ,'invocation' : 'ic'
    # ,'dodist' : 'dd'
    # ,'domelee' : 'dm'
    # ,'dosort' : 'ds'
}

raw_elt_to_id={
    elt_filtre['terre']      : 1,
    elt_filtre['feu']        : 2,
    elt_filtre['eau']        : 3,
    elt_filtre['air']        : 4,
    elt_filtre['dopou']      : 5,
    elt_filtre['cc']         : 6,
    elt_filtre['initiative'] : 7,
    elt_filtre['pp']         : 8,
    elt_filtre['sagesse']    : 9,
    elt_filtre['pods']       : 10,
    elt_filtre['pvp']        : 11,
    elt_filtre['pvm']        : 12,
    elt_filtre['retrait pa'] : 13,
    elt_filtre['retrait pm'] : 14,
    elt_filtre['esquive pa'] : 15,
    elt_filtre['esquive pm'] : 16,
    elt_filtre['repou']      : 17,
    elt_filtre['recri']      : 18,
    elt_filtre['tank']       : 19,
    elt_filtre['soin']       : 20,
elt_filtre['invocation']     : 21
}
classes_filtre={
    "tout" : "A"
    ,"feca" : "1"
    ,"osamodas" : "2"
    ,"enutrof" : "3"
    ,"sram" : "4"
    ,"xelor" : "5"
    ,"ecaflip" : "6"
    ,"eniripsa" : "7"
    ,"iop" : "8"
    ,"cra" : "9"
    ,"sadida" : "10"
    ,'sacrieur' : "11"
    ,"pandawa" : "12"
    ,"roublard" : "13"
    ,"zobal" : "14"
    ,"steamer" : "15"
    ,"eliotrope" : "16"
    ,"huppermage" : "17"
    ,"ouginak" : "18"
    ,"forgelance" : "20"
}

def folder_id_finder(folder_name,user,jeu='Dofus Touch'):
    base=f"{DOFUSBOOK_URL[jeu]}/api/stuffs/{DB_JEU_SHORT[jeu]}/public/"
    membre="?user="+user+"&sort=update-desc"

    # Crée un dossier temporaire unique pour le profil
    user_data_dir = tempfile.mkdtemp(prefix="selenium_chrome_folder")
    options = Options()
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options.add_argument("--profile-directory=Profile1")
    #TEST
    # options.add_argument("--remote-debugging-port=0")
    # options.add_argument("--no-sandbox")
    
    # options.add_argument("--no-default-browser-check")
    # options.add_argument("--no-first-run")
    # options.add_argument("--disable-single-process")
    # options.add_argument("--disable-extensions")
    # options.add_argument("--disable-session-crashed-bubble")
    # options.add_argument("--disable-infobars")
    #TESTEND
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-gpu")
    # options.add_argument("--headless=new")

    # service = Service("/usr/bin/chromedriver")  # ou /usr/local/bin/chromedriver
    # driver = webdriver.Chrome(service=service, options=options)
    driver = webdriver.Chrome(options=options)
    #HEADER CONNEXION DB activer le réseau et définir le header AVANT la navigation
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
        "headers": {
            HEADER_NAME: HEADER_VALUE
        }
    })
    
    driver.get(base+membre)

    try:
        pre_text = driver.find_element("tag name", "pre").text
        resp = json.loads(pre_text)
        # print(resp)
    except Exception as e:
        print("on n'a pas réussi à trouver les données, erreur :",e)
        print(driver.page_source)

    if "folders" not in resp:
        print(f"Erreur : pre_text = driver.find_element('tag name', 'pre').text ou resp = json.loads(pre_text) a échoué, url ={base+membre}")
        return "-1"
    fold_rep=resp["folders"]
    for fold in fold_rep:
        if fold["name"].lower()==folder_name.lower():
            return str(fold["id"])
    print(f"folder {folder_name} not found in user {user}")
    return "-1"

def url_builder(element="rien",classes="rien",page="1",user="996244-MetaPano",folder="-1",jeu='Dofus Touch'):
    #user="244671-warp"
    base=f"{DOFUSBOOK_URL[jeu]}/api/stuffs/{DB_JEU_SHORT[jeu]}/public/"
    membre="&user="+user+"&sort=update-desc"
    page_base="?page="
    filtre=""
    if type(element)==list:
        filtre+="&include="
        first=True
        for elt in element:
            if not first:
                filtre+="-"
            else:
                first=False
            filtre+=elt_filtre[elt]
    
    if type(classes)==list:
        filtre+="&classes="
        first2=True
        for cla in classes:
            if not first2:
                filtre+="-"
            else:
                first2=False
            filtre+=classes_filtre[cla]

    if folder!="-1":
        filtre+="&folder="+str(folder)
    
    return base+page_base+str(page)+membre+filtre


def get_stats(id,driver,jeu='Dofus Touch'):
    # TODO : fix les stats, des fois probablement à cause des fm ou autres, les carac vont être trop élevées, des choses doivent être comptées en double genre fm sur un item
    # Je ne les utilise pas pour le moment donc flemme de le faire, mais si on a besoin plus tard y'a ce bug
    url=f"{DOFUSBOOK_URL[jeu]}/api/stuffs/{DB_JEU_SHORT[jeu]}/public/{id}"
    # print(url)
    driver.get(url)
    try:
        pre_text = driver.find_element("tag name", "pre").text
        data = json.loads(pre_text)

    except:
        print("Erreur lors de la transformation en json dans get_stats")
        print(f"URL = {url}")
        perso={key: 0 for key in FR_KEYS}
        perso["DB_surl"]=0
        perso["Lvl"]=0
        perso["db_name"]=0
        perso["PA"]=0
        perso["PM"]=0
        perso["Invocation"]=0
        perso["Vitalité"]=0
        return perso
    
    perso={key: 0 for key in FR_KEYS}
    perso_stats=data["stuffStats"] # 1 element = 1 stat
    fmitems=data["fmItems"] # chaque element est un item sous forme dict, chaque element d'un item est un fm qui lui est rajouté
    fmglobal=data["fmGlobal"] #  1 element = 1 stat
    items=data["items"] #list d'items, chaque item est un dict dont la clef "effects" est une liste d'effets où chaque effet est un dict contenant les clefts suivantes 'name': 'nomdelastat','type': 'E', 'min': 0,'max': 0,
    panos=data["cloths"] # list de pano, chaque item est un dict dont la clef "effects" est une liste d'effets où chaque effet est un dict contenant les clefts suivantes 'name': 'nomdelastat','type': 'E', 'value' : 1
    

    
    perso["DB_surl"]=data["stuff"]["short_url"]
    perso["Lvl"]=data["stuff"]["character_level"]
    perso["db_name"]=data["stuff"]["name"]
    perso["PA"]=7
    if perso["Lvl"]<100:
        perso["PA"]-=1
    perso["PM"]=3
    perso["Invocation"]=1
    perso["Vitalité"]=50+5*perso["Lvl"]

    for elt in perso_stats:
        perso[TRAD_DB_STATS[elt]]+=perso_stats[elt]
    
    for elt in fmglobal:
        try:
            perso[TRAD_DB_STATS[elt]]+=fmglobal[elt]
        except:
            pass #au cas où y'a un effet rajouté que je reconnais pas, genre 10% dommages distance, go ignorer
    for item in fmitems:
        for elt in fmitems[item]:
            try:
                perso[TRAD_DB_STATS[elt]]+=fmitems[item][elt]
            except:
                pass #au cas où y'a un effet rajouté que je reconnais pas, genre 10% dommages distance, go ignorer
    for item in items:
        for stat in item["effects"]:
            if stat["type"]=='E':
                try:
                    if stat["min"]>=0:
                        perso[TRAD_DB_STATS[stat["name"]]]+=stat["max"]
                    else:
                        perso[TRAD_DB_STATS[stat["name"]]]+=stat["min"]
                except : # cas genre dommages pièges (pi) ou puissance pièges (pip) j'ignore
                    pass
    for pano in panos:
        for stat in pano["effects"]:
            if stat["type"]=='E':
                try:
                    perso[TRAD_DB_STATS[stat["name"]]]+=stat["value"]
                except:
                    pass #on ignore les stats inconnues
    #bonus dérivés de stats
    # perso["Soin"]+=max(0,perso["Intelligence"]/10//1)
    if jeu=="Dofus Touch":
        perso["Fuite"]+=int(max(0,perso["Chance"]/10//1))
        perso["Tacle"]+=int(max(0,perso["Agilité"]/10//1))
    else :
        perso["Fuite"]+=int(max(0,perso["Agilité"]/10//1))
        perso["Tacle"]+=int(max(0,perso["Agilité"]/10//1))
    perso["Esq. PA"]+=int(max(0,perso["Sagesse"]/10//1))
    perso["Esq. PM"]+=int(max(0,perso["Sagesse"]/10//1))
    perso["Ret. PA"]+=int(max(0,perso["Sagesse"]/10//1))
    perso["Ret. PM"]+=int(max(0,perso["Sagesse"]/10//1))
    perso["Initiative"]+=int(max(0,perso["Intelligence"]))+int(max(0,perso["Chance"]))+int(max(0,perso["Agilité"]))+int(max(0,perso["Force"]))

    return perso


def get_stuff_base_info(id,driver,jeu="Dofus Touch"):
    resp=get_stats(id,driver,jeu)
    ans={
        "DB_surl": resp["DB_surl"],
        "PA": resp["PA"],
        "PM": resp["PM"],
        "PO": resp["PO"],
        "Invo": resp["Invocation"],
        "Lvl" : resp["Lvl"]
        }
    return ans

# ################################################################
# # DB HANDLING
# ################################################################
# # Charger les variables d'environnement depuis le fichier .env
# load_dotenv()

# # Récupérer l'environnement
# environment = os.getenv("ENVIRONMENT", "windows")  # Par défaut, considérer que c'est Windows

# # Configuration selon l'environnement
# if environment == "windows":
#     db_user = "pc_wind"
#     db_password = os.getenv("DB_PASSWORD")
#     db_host = "192.168.1.193"  # IP du serveur MySQL
#     db_name = "PanoDB"
# elif environment == "server":
#     db_user = "localuser"  # Utilisateur sur le serveur
#     db_password = os.getenv("SERVER_DB_PASSWORD")
#     db_host = "localhost"  # MySQL est accessible localement sur le serveur
#     db_name = "PanoDB"
# else:
#     raise ValueError(f"Environnement inconnu : {environment}")

# # Créer l'URL de connexion
# CONNECTION_STRING = f"mysql+pymysql://{db_user}:{db_password}@{db_host}/{db_name}"


def upsert_stuff_data(stuff_list):
    """
    Met à jour ou insère les données de stuff dans la base de données.
    Supprime les stuff qui ne sont pas présents dans la liste d'entrée.
    
    Args:
        stuff_list: Liste de dictionnaires contenant les données de stuff
    """
    inserted_count = 0
    updated_count = 0
    deleted_count = 0
    error_count = 0
    
    # Extraire tous les DB_id de la liste d'entrée
    input_db_ids = [stuff["DB_id"] for stuff in stuff_list]
    
    # Utiliser une transaction pour s'assurer que les opérations sont atomiques
    with engine.begin() as connection:
        try:
            # 1. Identifier et supprimer les stuffs qui ne sont plus présents
            result = connection.execute(
                text("SELECT DB_id FROM Stuff WHERE DB_id NOT IN :ids"),
                {"ids": tuple(input_db_ids) if input_db_ids else (0,)}  # Éviter une liste vide
            ).fetchall()
            
            to_delete_ids = [row[0] for row in result]
            
            for db_id in to_delete_ids:
                # Supprimer d'abord les relations pour respecter les contraintes de clé étrangère
                connection.execute(
                    text("DELETE FROM Stuff_Classe WHERE DB_id = :db_id"),
                    {"db_id": db_id}
                )
                connection.execute(
                    text("DELETE FROM Stuff_Element WHERE DB_id = :db_id"),
                    {"db_id": db_id}
                )
                # Puis supprimer le stuff lui-même
                connection.execute(
                    text("DELETE FROM Stuff WHERE DB_id = :db_id"),
                    {"db_id": db_id}
                )
                deleted_count += 1
            
            # 2. Mettre à jour ou insérer les stuffs de la liste d'entrée
            for stuff in stuff_list:
                try:
                    # Vérifier si le stuff existe déjà
                    result = connection.execute(
                        text("SELECT DB_id FROM Stuff WHERE DB_id = :db_id"),
                        {"db_id": stuff["DB_id"]}
                    ).fetchone()
                    
                    if result:
                        # Update existing stuff
                        connection.execute(
                            text("""
                            UPDATE Stuff 
                            SET DB_surl = :db_surl, Nom = :nom, PA = :pa, PM = :pm, PO = :po, Invo = :invo, Lvl = :lvl, bibli_id = :bibli_id, bibli_name = :bibli_name,dossier_id = :dossier_id, dossier_name = :dossier_name
                            WHERE DB_id = :db_id
                            """),
                            {
                                "db_id": stuff["DB_id"],
                                "db_surl": stuff["DB_surl"],
                                "nom": stuff["Nom"],
                                "pa": stuff["PA"],
                                "pm": stuff["PM"],
                                "po": stuff["PO"],
                                "invo": stuff["Invo"],
                                "lvl" : stuff["Lvl"],
                                'bibli_id' : stuff["bibli_id"],
                                'bibli_name' : stuff["bibli_name"],
                                'dossier_id' : stuff["dossier_id"],
                                'dossier_name' : stuff["dossier_name"]
                            }
                        )
                        updated_count += 1
                    else:
                        # Insert new stuff
                        connection.execute(
                            text("""
                            INSERT INTO Stuff (DB_id, DB_surl, Nom, PA, PM, PO, Invo, Lvl, bibli_id, bibli_name, dossier_id, dossier_name)
                            VALUES (:db_id, :db_surl, :nom, :pa, :pm, :po, :invo, :lvl, :bibli_id, :bibli_name, :dossier_id, :dossier_name)
                            """),
                            {
                                "db_id": stuff["DB_id"],
                                "db_surl": stuff["DB_surl"],
                                "nom": stuff["Nom"],
                                "pa": stuff["PA"],
                                "pm": stuff["PM"],
                                "po": stuff["PO"],
                                "invo": stuff["Invo"],
                                "lvl" : stuff["Lvl"],
                                'bibli_id' : stuff["bibli_id"],
                                'bibli_name' : stuff["bibli_name"],
                                'dossier_id' : stuff["dossier_id"],
                                'dossier_name' : stuff["dossier_name"]
                            }
                        )
                        inserted_count += 1
                    
                    # Gérer les relations avec les classes
                    # D'abord, supprimer les anciennes relations pour mettre à jour proprement
                    connection.execute(
                        text("DELETE FROM Stuff_Classe WHERE DB_id = :db_id"),
                        {"db_id": stuff["DB_id"]}
                    )
                    
                    # Insérer les nouvelles relations
                    for classe_id in stuff["classes"]:
                        connection.execute(
                            text("""
                            INSERT INTO Stuff_Classe (ClasseID, DB_id)
                            VALUES (:classe_id, :db_id)
                            """),
                            {"classe_id": classe_id, "db_id": stuff["DB_id"]}
                        )
                    
                    # Gérer les relations avec les éléments
                    # D'abord, supprimer les anciennes relations pour mettre à jour proprement
                    connection.execute(
                        text("DELETE FROM Stuff_Element WHERE DB_id = :db_id"),
                        {"db_id": stuff["DB_id"]}
                    )
                    
                    # Insérer les nouvelles relations
                    for element_id in stuff["elements"]:
                        connection.execute(
                            text("""
                            INSERT INTO Stuff_Element (ElementID, DB_id)
                            VALUES (:element_id, :db_id)
                            """),
                            {"element_id": element_id, "db_id": stuff["DB_id"]}
                        )
                    
                except IntegrityError as e:
                    print(f"Erreur d'intégrité pour le stuff {stuff['DB_id']}: {e}")
                    error_count += 1
                except Exception as e:
                    print(f"Erreur lors du traitement du stuff {stuff['DB_id']}: {e}")
                    error_count += 1
        
        except Exception as e:
            print(f"Erreur générale lors de la mise à jour: {e}")
            raise
    
    return {
        "inserted": inserted_count,
        "updated": updated_count,
        "deleted": deleted_count,
        "errors": error_count
    }


def update_dts_surl(link_file_path):
    """
    Met à jour la colonne Stuff.DTS_surl à partir du fichier JSON
    généré par dtstuff.
    """

    # Lecture du fichier JSON
    file_path = Path(link_file_path)

    with file_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    update_query = text("""
        UPDATE Stuff
        SET DTS_surl = :dts_surl
        WHERE DB_id = :db_id
    """)

    updated = 0
    not_found = 0
    invalid = 0

    with engine.begin() as connection:
        for item in data:
            db_url = item.get("dbUrl")
            short_id = item.get("shortId")

            if not db_url or not short_id:
                invalid += 1
                continue

            # Extrait l'ID après /equipements/
            match = re.search(r"/equipements/(\d+)", db_url)

            if not match:
                print(f"URL invalide : {db_url}")
                invalid += 1
                continue

            db_id = int(match.group(1))

            result = connection.execute(
                update_query,
                {
                    "db_id": db_id,
                    "dts_surl": short_id,
                }
            )

            if result.rowcount > 0:
                updated += 1
            else:
                not_found += 1

    print(f"Mise à jour terminée :")
    print(f"  - {updated} ligne(s) mise(s) à jour")
    print(f"  - {not_found} DB_id introuvable(s)")
    print(f"  - {invalid} donnée(s) invalide(s)")

######################
# A MAJ AVEC NOUVEAU SYSTEME CUSTOM_BIBLIO FOLDER
######################
def cleaning_custom_biblio(custom_biblio): #find all used bibli_id and delete unused ones
    # eliminate guilds & channels that doesn't exist anymore/where the bot does not have access
    # find all used biblio
    # eliminate all unused biblio

    used_biblio=set()
    for server in custom_biblio:
        if not ("imported" in custom_biblio[server] and "alias" in custom_biblio[server] and len(custom_biblio[server].keys()) == 2): #if not bibli key
            # print(custom_biblio[server])
            for chanid_name in custom_biblio[server]:
                used_biblio.add(custom_biblio[server][chanid_name][0]) #add to used_biblio all the bibli_id i can find used

    bibli_to_delete=[]
    for bibli in custom_biblio:
        if ("imported" in custom_biblio[bibli] and "alias" in custom_biblio[bibli] and len(custom_biblio[bibli].keys()) == 2): #if biblio key
            if not bibli in used_biblio:
                bibli_to_delete.append(bibli)
    
    # print("nb de bibli à delete :", len(bibli_to_delete))
    
    #find all channels and servers that are not used anymore (can't be accessed by the bot)
    
    for key in bibli_to_delete:
        del custom_biblio[key]

    return custom_biblio

if __name__ == "__main__":


    # Récupération des id des différentes biblio dans le fichier custom_biblio.json

    custom_biblio_path = "custom_biblio.json"
    try:
        with open(custom_biblio_path, "r", encoding="utf-8") as f:
            custom_biblio = json.load(f)
        print("custom_biblio.json chargé avec succès.")
    except Exception as e:
        print(f"Erreur lors du chargement de custom_biblio.json : {e}")
        custom_biblio = {}

    # cleaning_custom_biblio(custom_biblio) #clean unused biblios but doesn't check for the server and channels that are not accessible anymore
    
    ###################################################
    # faut pas prendre toutes les biblio, mais sélectionner les dossiers nécessaires
    ###################################################
       
    biblio_to_scrape=[]#filled with ("bibli_id","dossier_id","dossier_name")
    for blibli_id, value in custom_biblio.items():
        try:
            first_val=value[list(value.keys())[0]]
            if "imported" in first_val and "alias" in first_val: #test pour savoir si on est dans une clé de biblio ou de guild, on teste si dans le premier élément de value, il y a les clés "imported" et "alias"
                for dossier_id in value :
                    if not "plateforme" in value[dossier_id].keys():
                        print(blibli_id,str(dossier_id),value[dossier_id]["dossier"],value[dossier_id]["jeu"])
                        biblio_to_scrape.append((blibli_id,str(dossier_id),value[dossier_id]["dossier"],value[dossier_id]["jeu"]))# l'idée c'est de récupérer les ("bibli_id","dossier_id","dossier_name") de toutes les bibli à scraper
                    else:
                        if value["plateforme"]!="DTS": #on ignore les biblio purement DTS à cette étape, on s'intéresse qu'à DB
                            print(blibli_id,str(dossier_id),value[dossier_id]["dossier"],value[dossier_id]["jeu"])
                            biblio_to_scrape.append((blibli_id,str(dossier_id),value[dossier_id]["dossier"],value[dossier_id]["jeu"]))# l'idée c'est de récupérer les ("bibli_id","dossier_id","dossier_name") de toutes les bibli à scraper                        
        except Exception as e:
            print(f"/!\\ SCRAPING DB : erreur dans la récupération des biblio à scrape | blibli_id : {blibli_id} | value : {value} | dossier_id : {dossier_id} | Erreur {e}")
    # print(f"biblio à scrape : {biblio_to_scrape})
    page_maxsize=20
    stuff_liste=[]
    print("Début du scraping")
    # print(biblio_to_scrape)

    # Crée un dossier temporaire unique pour le profil
    user_data_dir = tempfile.mkdtemp(prefix="selenium_chrome_")
    options = Options()
    options.add_argument(f"--user-data-dir={user_data_dir}")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-gpu")
    # options.add_argument("--headless=new")
    # service = Service("/usr/bin/chromedriver")  # ou /usr/local/bin/chromedriver
    # driver = webdriver.Chrome(service=service, options=options)
    
    driver = webdriver.Chrome(options=options)

    #HEADER CONNEXION DB activer le réseau et définir le header AVANT la navigation
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
        "headers": {
            HEADER_NAME: HEADER_VALUE
        }
    })


    for biblio_id,dossier_id,dossier_name,jeu in biblio_to_scrape:
        print(f"Scraping bibli : {custom_biblio[biblio_id]['-1']['alias'][-1]} | dossier : {dossier_name} | jeu : {jeu}")
        taille=page_maxsize
        i=1
        temp_stuff_liste=[]
        err_flag=False #passe à true si il y a eu une erreur
        # print(biblio)
        while taille==page_maxsize:
            # print('page :',i,"taille :",taille)
            url=url_builder(page=i,user=biblio_id+'-db',folder=dossier_id,jeu=jeu)

            try:
                #requests
                # resp=req.get(url).json()["rows"]

                #selenium
                driver.get(url)
                # print(url)
                try:
                    pre_text = driver.find_element("tag name", "pre").text
                    resp = json.loads(pre_text)["rows"]
                    # print(resp)
                except Exception as e:
                    err_flag=True
                    print("/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\")
                    print("On n'a pas réussi à trouver les données, url :")
                    print(url)
                    print("Erreur :",e)
                    print("Code Page :")
                    print(driver.page_source)
                    print("/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\/!\\")


                taille=len(resp)
                # print(f"biblio_id : {biblio_id},dossier_id : {dossier_id},page : {i}, taille : {taille}, url : {url}")
                for stuff in resp:
                    url_test=f"{DOFUSBOOK_URL[jeu]}/api/stuffs/{DB_JEU_SHORT[jeu]}/public/{stuff['id']}" #pour tests

                    if len(stuff["allowed_classes"])==0:
                        stuff["allowed_classes"].append(0)

                    ## pas nécessaire car on a déjà dossier_id et dossier_name
                    if stuff["folder_id"] is None:
                        temp_dossier_id=-1
                        temp_dossier_name="tout"
                    else:                    
                        temp_dossier_id=stuff["folder_id"]
                        temp_dossier_name=stuff["folder"]["name"]

                    #on prend le premier alias de tout si il y a tout, et sinon le premier alias du premier dossier
                    if "-1" in custom_biblio[biblio_id]:
                        bibli_name=custom_biblio[biblio_id]["-1"]["alias"][0]
                    else:
                        bibli_name=custom_biblio[biblio_id][list(custom_biblio[biblio_id].keys())[0]]["alias"][0]

                    stuff_base_info=get_stuff_base_info(stuff['id'],driver,jeu)
                    temp_dict={
                        "DB_id": stuff['id'],
                        "DB_surl": stuff_base_info["DB_surl"],
                        "Nom": stuff["name"],
                        "PA": stuff_base_info["PA"],
                        "PM": stuff_base_info["PM"],
                        "PO": stuff_base_info["PO"],
                        "Invo": stuff_base_info["Invo"],
                        "Lvl" : stuff_base_info["Lvl"],
                        "classes": stuff["allowed_classes"],
                        "elements": [ raw_elt_tags_to_id[elt_raw] for elt_raw in stuff["tags"] if elt_raw!=6 ], #6=PO on ignore ce filtre car inutilisé
                        "bibli_id": biblio_id,
                        "bibli_name": bibli_name,
                        "dossier_id" : temp_dossier_id,
                        "dossier_name" : temp_dossier_name
                    }
                    # print(url_test,"ID",temp_dict["DB_id"],"ELEMENT",temp_dict["elements"],"CLASSES",temp_dict["classes"])
                    if temp_dict!=-1:
                        temp_stuff_liste.append(temp_dict)
                    else:
                        print(f"Erreur dans la récupération des stats du stuff {stuff['id']}")
                # print("page "+str(i)+" finie")    
                i+=1
            except Exception as e:
                err_flag=True
                print("Erreur lors de la recupération des infos sur les stuffs")
                print(f"URL : {url}")
                print(f"Exception : {e}")
                print(f"stuff problématique : {url_test}")
                taille=0 #pour sortir de la boucle
                err_flag=True #on ignore ce dossier quand y'a une erreur

        nbstuffstrouvés=len(temp_stuff_liste)
        if nbstuffstrouvés<1001 and not err_flag: #do not add to the DB biblio that are bigger than 1000 stuff
            stuff_liste=stuff_liste+temp_stuff_liste
            print(f"Scraping {custom_biblio[biblio_id]['-1']['alias'][-1]} ok, {nbstuffstrouvés} stuffs trouvés")
        elif nbstuffstrouvés>=1001:
            print(f"Erreur scraping, trop de stuffs dans la biblio : {nbstuffstrouvés} trouvés")
        elif err_flag:
            print(f"Erreur scraping, quelque chose a foiré")

    
    driver.quit()
    print("Scraping Terminé")
    # Appeler la fonction avec les données
    print("Mise à jour PanoDB")
    result = upsert_stuff_data(stuff_liste)

    #update le fichier custom_biblio.json
    if result["errors"] == 0:
        for biblio_id,dossier_id,dossier_name,jeu in biblio_to_scrape:
            custom_biblio[biblio_id][dossier_id]["imported"]=True
    # Write the updated dictionary to the JSON file
    try:
        with open("custom_biblio.json", "w", encoding="utf-8") as file:
            json.dump(custom_biblio, file, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Error writing to custom_biblio.json: {e}")
    
    print(f"Résultat: {result['inserted']} insérés, {result['updated']} mis à jour, {result['deleted']} supprimés, {result['errors']} erreurs")

    # récupération des id DTS pour la bibli MetaPano
    DTS_LINK_FILE_PATH="../dtstuff-metapano/output/metapano-links.json"
    update_dts_surl(DTS_LINK_FILE_PATH)

    # Scraping des bibli DTS
    DTS_METAPANO_FOLDER_PATH="../dtstuff-metapano/"

    DTS_biblio_to_scrape=[]
    for blibli_id, value in custom_biblio.items():
        try:
            first_val=value[list(value.keys())[0]]
            if "imported" in first_val and "alias" in first_val: #test pour savoir si on est dans une clé de biblio ou de guild, on teste si dans le premier élément de value, il y a les clés "imported" et "alias"
                for dossier_id in value :
                    if "plateforme" in value[dossier_id].keys():
                        if value[dossier_id]["plateforme"]=="DTS": #ici on ne s'intéresse qu'aux bibli DTS
                            print(blibli_id,str(dossier_id),value[dossier_id]["dossier"],value[dossier_id]["jeu"])
                            DTS_biblio_to_scrape.append((blibli_id,str(dossier_id),value[dossier_id]["dossier"],value[dossier_id]["jeu"]))# l'idée c'est de récupérer les ("bibli_id","dossier_id","dossier_name") de toutes les bibli à scraper
        except Exception as e:
            print(f"/!\\ SCRAPING DTS : erreur dans la récupération des biblio à scrape | blibli_id : {blibli_id} | value : {value} | Erreur {e}")

    #il faut executer "npm run export -- --player=Pseudo --out=Pseudo_liens_DTS.json" pour chaque bibli DTS
    for bibli in DTS_biblio_to_scrape:
        resultat = subprocess.run(
            ["npm", "run", "export", "--", f"--player={bibli}", f"--out={bibli}_liens_DTS.json"],
            cwd=DTS_METAPANO_FOLDER_PATH,
            capture_output=True,
            text=True
        )
        # Afficher la sortie et les erreurs
        print("Sortie standard :", resultat.stdout)
        print("Erreurs :", resultat.stderr)
        print("Code de retour :", resultat.returncode)

    #TODO: lecture de tous les fichiers Pseudo_liens_DTS.json et remplissage de la base de données (l'affichage dans le cas où il n'y a que des liens DTS est fait)
    # modification sur la base car qui dit pas de lien DB dit pas d'id DB (relou)