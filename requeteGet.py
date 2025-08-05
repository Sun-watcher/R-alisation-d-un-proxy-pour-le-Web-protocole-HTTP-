import requests, re

# Configuration des proxies
proxies = {
    'http': 'http://localhost:8080'
}

# Nom du fichier de sortie
output_file = "response.txt"

try:
    # Effectuer la requête GET
    response = requests.get('http://p-fb.net', proxies=proxies)
    
    # Écrire la réponse dans un fichier
    with open(output_file, 'w', encoding='utf-8') as file:
        file.write(response.text)
    
    print(f"Réponse écrite dans le fichier : {output_file}")
except Exception as e:
    print(f"Erreur : {e}")
