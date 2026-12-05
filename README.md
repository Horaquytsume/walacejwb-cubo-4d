# ◈ WalaceJWB — Cubo 4D

Um protótipo interativo em Python que anima a projeção de um hipercubo (tesseract) de quatro dimensões em uma tela 2D. Criado a partir de uma conversa com o Gemini e publicado para estudo e experimentação.

## ✨ O que tem no projeto

- 16 vértices e 32 arestas, com rotações em planos 4D e projeção em perspectiva.
- Luz interativa, animação de partículas, zoom e painéis de dados.
- Alternância de fundo, exportação de imagem PNG e dados em JSON.
- Modo visual de ampliação das partículas.

**Importante:** é uma visualização artística e matemática, não um objeto físico 4D nem uma simulação científica de átomos ou microscopia. A transparência nativa da janela é específica do Windows; em outros sistemas há fundo quadriculado como alternativa.

## 🚀 Como executar no computador

É necessário ter Python 3 e um ambiente gráfico de desktop. No terminal, dentro da pasta do projeto:

```bash
python -m pip install -r requirements.txt
python walacejwb_cubo_prototipo.py
```

No Windows, se necessário, use `py` em vez de `python`. É código-fonte para computador, não um APK para Android.

## 🎮 Controles

| Controle | Ação |
|---|---|
| Arrastar o mouse | Girar o cubo |
| Roda do mouse | Zoom |
| Espaço | Pausar ou retomar a rotação |
| D / H | Alternar ou ocultar dados |
| B | Alternar fundo |
| F | Alternar luz automática |
| Z | Alternar ampliação das partículas |
| M / T | Alternar modo opaco / rótulos |
| [ e ] | Ajustar potência da luz |
| Q / E | Ajustar distância da projeção 4D |
| P / S | Salvar PNG / dados JSON na pasta atual |
| R / Esc | Restaurar / sair |

Há suporte a eventos de toque quando oferecidos pelo sistema e pelo Pygame; gestos e transparência não foram testados em dispositivos reais.

## 🧪 Estado

Protótipo experimental. A sintaxe foi verificada e o programa iniciou em ambiente gráfico virtual; interface visual, transparência no Windows e controles de toque ainda precisam de testes em aparelhos reais. O desempenho pode variar conforme o computador.
