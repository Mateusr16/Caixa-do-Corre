# Motoboy 3D (Blender)

## V4 (atual) — Blender 5.3, 30 fps

Pasta de trabalho no PC: `Desktop/Motoboy_Caixa_do_Corre_3D/`
(`Motoboy_Caixa_do_Corre_v4.blend` em resolução cheia, `motoboy_app_v3.glb` = ponto de partida,
`acoes_v4.json` e `export_v4_relatorio.json`). O `.blend` v3 não estava no PC, então o v4 parte do GLB v3
(que já tinha esqueleto, pesos e materiais).

```
blender -b --factory-startup --python anim_v4.py -- --glb motoboy_app_v3.glb --save Motoboy_Caixa_do_Corre_v4.blend --info acoes_v4.json
blender -b Motoboy_Caixa_do_Corre_v4.blend --python export_v4.py -- --out <repo>/www/boneco/motoboy_app.glb
blender -b Motoboy_Caixa_do_Corre_v4.blend --python render_v4.py -- --out previa --clips Pulo,Feliz   (folhas de conferência)
```

- `anim_v4.py`: ossos novos + pesos, e todas as animações (poses-chave + spline, overlap por osso,
  IK de pés e mãos, mola da mochila assada). Pode rodar de novo à vontade (refaz tudo).
- `export_v4.py`: decimate das peças densas (capacete, logo, textos LS2) refazendo o contorno preto,
  e exporta o GLB sem UV (não há texturas). Não salva o `.blend`.
- `render_v4.py`: folhas de quadros (EEVEE) por clipe ou `--shots Clipe:quadro,...`.

GLB atual (`www/boneco/motoboy_app.glb`): **3,24 MB, 45.754 vértices** (antes 8,2 MB / 139 mil).
O peso estava no capacete (decalques, viseira, casco), no logo do peito e nos textos LS2; esses foram
decimados (~22–30% da base) com o contorno refeito. Dedos, solas, cadarços e roupa já eram leves
(80–340 vértices por peça) e ficaram iguais. Animação: chaves quadro a quadro afinadas (só ficam os
quadros que a interpolação linear não reproduz), ~0,33 MB.

### Ossos (nomes exatos no GLB)

`root, hips, spine, chest, neck, head, bag, eye.L, pupil.L, eye.R, pupil.R,`
`clavicle.L/R, upper_arm.L/R, forearm.L/R, hand.L/R,`
`thumb.01–03.L/R, index.01–03.L/R, middle.01–03.L/R, ring.01–03.L/R, pinky.01–03.L/R,`
`thigh.L/R, shin.L/R, foot.L/R, toe.L/R`

- `bag` (filho de `chest`, substitui o antigo `backpack`): mochila (Mochila_*, Alca_topo_*, Refletivo_costas)
  e a parte de trás das alças (Alca_mochila.*). Pivô no alto da mochila; balança com mola já assada nos clipes.
- `eye.L/R` (filhos de `head`): Cap_olhos + Cap_olhos_aro. A expressão vem de escala/posição/inclinação.
- `pupil.L/R` (filhos de `eye.*`): Cap_iris + Cap_pupila. Olham pros lados e mudam de tamanho.
- No three.js o GLTFLoader tira o ponto dos nomes (`hand.R` → `handR`); `moto3d.js` já procura as duas formas.

Canais animados: rotação em todos os ossos; posição e escala só em `root` (pulo/agacha, amassar/esticar),
`eye.*` e `pupil.*`.

### Clipes (prefixo `MB_`)

| Clipe | Tipo | Duração | O que faz | O que a mão segura |
|---|---|---|---|---|
| `MB_Parado` | loop | 4,0 s | respira, troca o peso de perna, olha em volta (olhos antes da cabeça), pisca | nada |
| `MB_Feliz` | loop | 1,33 s | passinho de lado com quique, punhos bombando, olhos felizes (apertados) | nada (punhos fechados) |
| `MB_Triste` | loop | 3,2 s | cabisbaixo, chuta uma pedrinha com o pé direito, suspira; pálpebra baixa | nada |
| `MB_Assustado` | loop | 2,0 s | encolhido, treme, olha rápido pra esquerda/direita/cima; pupilas pequenas | nada (mãos abertas) |
| `MB_Tchau` | ociosa (uma vez) | 2,2 s | antecipa, levanta o braço direito e acena 5 vezes | nada (mão direita aberta) |
| `MB_Alongar` | ociosa | 3,33 s | braços pra cima na ponta dos pés, inclina pros lados, chacoalha os braços | nada |
| `MB_Celular` | ociosa | 3,6 s | tira o celular, digita com o polegar, ri, guarda | **mão direita (`hand.R`): celular**, quadros ~14–96 |
| `MB_AjeitarCapacete` | ociosa | 2,8 s | mãos nos lados do capacete, gira e encaixa, termina com joinha | nada (joinha com a direita) |
| `MB_Pulo` | evento | 1,67 s | agacha, salta com soco no ar (direita), aterrissa amassando | nada (punho direito fechado) |
| `MB_Dinheiro` | evento | 3,2 s | conta as notas (5 passadas) e comemora com o punho | **mão esquerda (`hand.L`): maço de notas**; a direita folheia e depois comemora |
| `MB_Comendo` | evento | 3,2 s | leva o lanche à boca, morde 2 vezes, mastiga, bate na barriga | **mão direita (`hand.R`): lanche** |
| `MB_Gasolina` | evento | 2,8 s | levanta o galão pesado, o corpo pende, suspira | **mão esquerda (`hand.L`): galão** (o clipe termina ainda segurando) |
| `MB_Manutencao` | evento | 3,0 s | aperta com a chave girando o punho, depois limpa a testa com a esquerda | **mão direita (`hand.R`): chave de boca** |
| `MB_Nota` | evento | 2,2 s | segura a nota, ela escapa (~0,4 s), tenta pegar 2 vezes, desanima | **mão direita (`hand.R`): nota** (sai voando por volta de 0,4 s) |

Expressões dos olhos: Feliz/Tchau/Pulo/Dinheiro = apertados (felizes); Triste/Nota (fim) = pálpebra baixa e
inclinada; Assustado/Nota (susto) = olhos grandes, pupila pequena; Alongar = fechados; Celular/Dinheiro/Manutenção
= olhando pra baixo, pra mão. Os loops piscam sozinhos. Limite: só com ossos o olho "feliz" é um olho achatado
e levantado (lê como sorriso apertado), não um arco desenhado; um arco de verdade pediria shape key.

Os eventos começam e terminam perto da pose do `MB_Parado` (quadro 0), pra transição curta ficar limpa.
Pros objetos na mão: `hand.*` aponta da munheca pros dedos (eixo Y do osso); o `moto3d.js` v3 prendia em
`(0, .11, -.02)` no espaço do osso.

## V3 (anterior)

- `anim_v3.py` corrige os grupos de pesos sem lado (mangas, calça, tênis) e cria as animações a 24 fps.
- No app, `www/boneco/moto3d.js` toca as animações com three.js (em `www/lib`) e transição suave.
  Sem WebGL, o app usa o boneco 2D (`sprite.js`).
