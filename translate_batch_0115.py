import json
import re

with open('/home/ubuntu/ella-repos/starfield-star-wars-genesis-portugues-brasileiro/translation-work/translations/batch-0115.jsonl', 'r', encoding='utf-8') as f:
    entries = [json.loads(line) for line in f]

NBSP = '\u00a0'

fr_to_pt = {}

for e in entries:
    fr = e['FR']
    if fr in fr_to_pt:
        continue
    
    pt = ""
    
    if fr == "Des pillards. J'aurais dû m'en douter.":
        pt = "Pilhadores. Deveria ter desconfiado."
    elif fr == "Ah, oui. C'est le service gratuit qui propose de garder toutes les richesses les plus grandes ici.":
        pt = "Ah, sim. É o serviço grátis que propõe guardar todas as maiores riquezas aqui."
    elif fr == "Ce n'est pas bon pour vous. Mais vous le savez déjà.":
        pt = "Não é bom pra você. Mas você já sabe disso."
    elif fr == "J'espère que nous pourrons continuer nos explorations plus tard ce soir... ensemble.":
        pt = "Espero que a gente possa continuar nossas explorações mais tarde hoje... juntos."
    elif fr == "Combinaison prête. Je suis paré. Allons voir un peu ce que ce monde nous réserve.":
        pt = "Traje pronto. Tô pronto. Bora ver o que esse mundo nos reserva."
    elif fr == "Vous avez vraiment fait exprès de lâcher ça\u00a0?":
        pt = "Você largou isso de propósito mesmo?"
    elif fr == "Dites-moi si vous avez besoin d'un coup de main.":
        pt = "Me avisa se precisar de ajuda."
    elif fr == "Savoir nager est une compétence cruciale pour un explorateur, oui...":
        pt = "Saber nadar é habilidade crucial pra explorador, sim..."
    elif fr == "Vous n'avez pas l'air dans votre assiette. Faisons une pause et allons voir un m\u00e9decin.":
        pt = "Você não tá bem. Bora dar uma pausa e ver um médico."
    elif fr == "Une chose est s\u00fre... O\u00f9 qu'ils aillent, les humains consomment un sacr\u00e9 paquet de ressources.":
        pt = "Uma coisa é certa... Onde quer que vão, humanos consomem um monte de recursos."
    elif fr == "Hah. Je dirais retourner en ville et payer à boire aux mineurs qu'on croise dans la Fonderie.":
        pt = "Hah. Diria voltar pra cidade e pagar uma pros mineiros que a gente encontra na Fundição."
    elif fr == "Faites gaffe, boss\u00a0!":
        pt = "Cuidado, chefe!"
    elif fr == "Ces clowns ont abattu une arme\u00a0!":
        pt = "Esses palhaços derrubaram uma arma!"
    elif fr == "Non, je l'ai jamais revue. Elle avait de l'\u00e9quipement \u00e0 moi quand elle a fil\u00e9, en plus. Il m'a fallu":
        pt = "Não, nunca mais a vi. Ela tava com um equipamento meu quando vazou, além do mais. Me custou"
    elif fr == "J'espère que vous n'aurez pas d'ennuis.":
        pt = "Espero que você não tenha problemas."
    elif fr == "Vous \u00eates quelqu'un de bien.":
        pt = "Você é uma boa pessoa."
    elif fr == "Je n'arrive pas \u00e0 croire que vous risquiez votre vie pour nous. Merci.":
        pt = "Não acredito que você arriscou sua vida por nós. Valeu."
    elif fr == "Il va falloir que je trouve du mat\u00e9riel m\u00e9dical.":
        pt = "Vou ter que arrumar material médico."
    elif fr == "Ils ont pris notre camarade. Vous devez nous aider\u00a0!":
        pt = "Levaram nosso camarada. Você tem que nos ajudar!"
    elif fr == "Notre avant-poste subit des attaques de criminels arm\u00e9s.":
        pt = "Nosso posto avançado tá sofrendo ataques de criminosos armados."
    else:
        pt = fr
    
    fr_to_pt[e['FR']] = pt

print(f"Translated {len(fr_to_pt)} unique strings")

entry_translations = {}
for e in entries:
    fid = e['id']
    fr = e['FR']
    pt = fr_to_pt.get(fr, fr)
    entry_translations[fid] = pt

NBSP = '\u00a0'
for fid, ptbr in list(entry_translations.items()):
    ptbr = re.sub(r'(\d+)%', lambda m: m.group(1) + NBSP + '%', ptbr)
    ptbr = re.sub(r'(\d+) %', lambda m: m.group(1) + NBSP + '%', ptbr)
    entry_translations[fid] = ptbr

with open('/home/ubuntu/ella-repos/starfield-star-wars-genesis-portugues-brasileiro/translation-work/batch-0115-translations.json', 'w', encoding='utf-8') as f:
    json.dump(entry_translations, f, ensure_ascii=False, indent=2)

print(f"Translated {len(fr_to_pt)} unique strings, {len(entry_translations)} entries")
