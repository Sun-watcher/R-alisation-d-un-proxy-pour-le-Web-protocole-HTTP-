import socket, re, sys, os, ssl, select, threading

# Nous remercions M.GPT pour toutes ces expressions régulières

# Interface de configuration HTML
CONFIG_PAGE = """\
<!DOCTYPE html>
<html>
<head><title>Configuration du Proxy</title></head>
<body>
    <h1>Configuration du Proxy</h1>
    <form method="POST" action="/config">
        <label>Mots interdits :</label><br>
        <textarea name="blocked_words" rows="5" cols="50">JE NE VEUX PAS DE BLOCUS</textarea><br><br>
        
        <label>Mots a censures :</label><br>
        <textarea name="mot_a_censurer" rows="5" cols="50">P-F. Bonnefoi</textarea><br><br>
        
        <label>Censures par :</label><br>
        <textarea name="la_censure" rows="5" cols="50">Jesus</textarea><br><br>
        
        <button type="submit">Enregistrer</button>
    </form>
</body>
</html>

"""

separateur = [" "]

def separer_requete(requete, separateur=separateur):
    requete_separee = [requete]
    for sep in separateur:
        requete_separee = [item for sublist in (item.split(sep) for item in requete_separee) for item in sublist]
    return requete_separee

def decomposer_url(url):
    hote = ""
    hote_cherche = re.search(r'^(?:http[s]?:\/\/)?([^:/?#]+)', url)
    if hote_cherche:
        hote = hote_cherche.group(1)
    
    port = 80
    port_cherche = re.search(r"(?<=:)(\d+)(?=/|$)", url)
    if port_cherche:
        port = port_cherche.group(1)
    
    chemin_acces = "/"
    chemin_acces_cherche = re.search(r'[^:/?#]+(/[^?#]*)', url)
    if chemin_acces_cherche:
        chemin_acces = chemin_acces_cherche.group(1)
    
    return (hote, int(port), chemin_acces)

def CONNECT_handler(nom_serveur, port_serveur, http_version, socket_navigateur, socket_serveur):
    try:
        # Création du tunnel vers le serveur
        # et envoie le résultat de la connexion au navigateur
        socket_serveur.connect((nom_serveur, port_serveur))
        reponse = f"{http_version} 200 CONNECTION ESTABLISHED\r\n\r\n"
        socket_navigateur.sendall(reponse.encode())
    except Exception as e:
        print(f"Erreur dans CONNECT_handler : {e}")
        socket_serveur.close()
        socket_navigateur.close()
        return

    # Envoie des paquets clients vers le serveur et inversement
    sockets_a_surveillees = [socket_navigateur, socket_serveur]
    while 1:
        (socket_lisible, _, _) = select.select(sockets_a_surveillees, [], [])
        for sock in socket_lisible:
            # Navigateur envoie sa requête au serveur
            if(sock == socket_navigateur):
                navigateur_data = socket_navigateur.recv(4096)
                if not navigateur_data:
                    socket_serveur.close()
                    socket_navigateur.close()
                    return
                socket_serveur.sendall(navigateur_data)
                
            # Serveur envoie sa réponse au navigateur
            elif(sock == socket_serveur):
                serveur_data = socket_serveur.recv(4096)
                if not serveur_data:
                    socket_serveur.close()
                    socket_navigateur.close()
                    return
                socket_navigateur.sendall(serveur_data)

def GET_handler(commande, chemin_acces, nom_serveur, http_version, socket_navigateur, socket_serveur, censures, nouveaux_mots, blocus):
    try:
        socket_serveur.connect((nom_serveur, 80))
        requete_serveur = f"{commande} {chemin_acces} {http_version}\r\nHost: {nom_serveur}\r\nConnection: close\r\n\r\n"
        socket_serveur.sendall(requete_serveur.encode())
        
        # ---Traitement de la réponse du serveur---
        reponse_serveur = b""
        while(1):
            data = socket_serveur.recv(1024)
            if not data:
                break
            reponse_serveur += data
        
        if not reponse_serveur:
            socket_serveur.close()
            socket_navigateur.close()
            return
        
        reponse_serveur = filtrage(reponse_serveur, censures, nouveaux_mots, blocus)
            
        socket_navigateur.sendall(reponse_serveur)
    except Exception as e:
        print(f"Erreur dans GET_handler : {e}")
        socket_navigateur.close()
        socket_serveur.close()

def PROXY_config(socket_navigateur):
    try:
        config_page = CONFIG_PAGE.format(
            blocked_words=", ",
            censures=", ",
            nouveaux_mots=","
        )
        content_length = len(config_page.encode())
        headers = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
        reponse = headers + f"{content_length}".encode() + b"\r\n\r\n" + CONFIG_PAGE.encode()
        socket_navigateur.sendall(reponse)
        socket_navigateur.close()
    except Exception as e:
        print(f"Erreur dans PROXY_config : {e}")
        socket_navigateur.close()
        

def filtrage(reponse_serveur, censures, nouveaux_mots, blocus):
    header, body = reponse_serveur.split(b"\r\n\r\n", 1)
    body = body.decode()
    
    if b"Content-Type: text/html" in header:
        # Insérer du texte dans le titre
        body = re.sub(r"<title>(.*?)</title>", r"<title>\1 Modifié par Proxy</title>", body)
        
        # Remplacer les mots par leur censure
        limite = 0
        if(len(censures) >= len(nouveaux_mots)):
            limite = len(nouveaux_mots)
        else:
            limite = len(censures)
        
        for i in range (limite):
            body = body.replace(censures[i], nouveaux_mots[i])
        
        # Bloquer l'accès
        for mot in blocus:
            if(mot in body):
                body = re.sub(r"<html.*?>.*?</html>",r"<html'>\n<title>BLOCUS</title>\n<body>Le contenu a été bloqué</body>\n</html>", body, flags=re.DOTALL)
        
        # Supprimer fichier mp4
        if(".mp4" in body):
            body = re.sub(r"<video\b[^>]*>(.*?)</video>", r"", body, flags=re.DOTALL)
            

    
    content_length = len(body.encode())
    header = re.sub(b"Content-Length: \d+", f"Content-Length: {content_length}".encode(), header)
    reponse_modifie =  header + b"\r\n\r\n" + body.encode()
    return reponse_modifie

def POST_PROXY_config_handler(socket_navigateur, requete):
    try:
        parametre = requete[len(requete) - 1]

        # Extraction des paramètres
        # [0] = mots bloqués
        # [1] = mots censurés
        # [2] = leur censure
        parametre = re.search(r"blocked_words=.*", parametre).group()
        parametre = parametre.split("&")
        parametre = [item.split('=', 1)[1].replace('+', ' ').split('%2C') for item in parametre]
        
        global blocus, censures, nouveaux_mots
        blocus = parametre[0]
        censures = parametre[1]
        nouveaux_mots = parametre[2]
        
        response = "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n"
        response += "<html><body><h1>Configuration mise à jour</h1></body></html>"
        socket_navigateur.sendall(response.encode())
    except Exception as e:
        print(f"Erreur dans POST_PROXY_config_handler : {e}")
        socket_navigateur.close()

def POST_handler(requete_raw, nom_serveur, socket_navigateur, socket_serveur):
    try:
        socket_serveur.connect((nom_serveur, 80))
        socket_serveur.sendall(requete_raw.encode())
        
        # Traitement de la réponse du serveur
        reponse_serveur = b""
        while(1):
            data = socket_serveur.recv(1024)
            if not data:
                break
            reponse_serveur += data
        
        if not reponse_serveur:
            socket_serveur.close()
            socket_navigateur.close()
            return
            
        socket_navigateur.sendall(reponse_serveur)
    except Exception as e:
        print(f"Erreur dans POST_HANDLER : {e}")
        socket_navigateur.close()
        socket_serveur.close()
        
        
def navigateur_handler(socket_navigateur, censures, nouveaux_mots, blocus):
    # ---Récuperer et traiter la requête---
    requete_raw = socket_navigateur.recv(1024)
    requete = separer_requete(requete_raw.decode())
    
    try:
        commande = requete[0]
        (nom_serveur, port_serveur, chemin_acces) = decomposer_url(requete[1])
        http_version = requete[2].split('\r\n')[0].split()[0]

        # ---Envoie la requête au serveur---
        socket_serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
        # Connexion TLS
        if(commande == "CONNECT"):
            CONNECT_handler(nom_serveur, port_serveur, http_version, socket_navigateur, socket_serveur)
            
        # Commande GET ou POST
        elif (commande == "GET"):
            if(nom_serveur + chemin_acces == "proxy/config"):
                PROXY_config(socket_navigateur)
            else:
                print(nom_serveur+chemin_acces)
                GET_handler(commande, chemin_acces, nom_serveur, http_version, socket_navigateur, socket_serveur, censures, nouveaux_mots, blocus)
        elif(commande == "POST"):
            if(nom_serveur == "proxy"):
                POST_PROXY_config_handler(socket_navigateur, requete)
            else:
                POST_handler(requete_raw, nom_serveur, socket_navigateur, socket_serveur)
            
    except Exception as e:
        print(e)



adresse_serveur = 'localhost'
numero_port = 8080

socket_proxy = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
socket_proxy.bind((adresse_serveur, numero_port))
socket_proxy.listen(socket.SOMAXCONN)

censures = ["P-F. Bonnefoi", "Un autre truc"]
nouveaux_mots = ["Jesus"]
blocus = ["JE NE VEUX PAS DE BLOCUS"]


print(f'Serveur proxy en écoute sur {adresse_serveur}:{numero_port}')

while 1:
    # Navigateur vers proxy
    (socket_navigateur, adresse_navigateur) = socket_proxy.accept()
    print("Connexion établie adresse_navigateur : ", adresse_navigateur)
    
    thread = threading.Thread(target=navigateur_handler, args=(socket_navigateur,censures,nouveaux_mots,blocus))
    thread.daemon = True
    thread.start()
            
