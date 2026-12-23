<img src="Quadro.png" width="68" alt="">

# Quadro

Organize sua coleção de HQs, mangás e vídeos no Windows e envie por USB para o iPad. Os quadrinhos ficam no iBooks e os vídeos no VLC.

**[Baixar para Windows x64](https://github.com/xdsavio/quadro/releases/download/v0.4.0/Quadro-0.4.0-Windows-x64.zip)** · [Versões](https://github.com/xdsavio/quadro/releases) · [Como instalar](#como-instalar)

![Biblioteca de demonstração do Quadro com dez capas fictícias](docs/biblioteca.png)

## Como instalar

1. Extraia o ZIP em uma pasta em que você possa gravar. Mantenha `Quadro.exe` e `_internal` juntos.
2. Abra **Quadro.exe**. Na primeira vez, o Quadro baixa cerca de 315 MB de componentes. Reserve 2 GB livres para a instalação. Depois, as bibliotecas ocupam cerca de 782 MB em `%LOCALAPPDATA%\Quadro\Bibliotecas`.
3. Para criar um atalho, clique com o botão direito em **Quadro.exe** e escolha **Enviar para → Área de trabalho**. No Windows 11, essa opção fica em **Mostrar mais opções**.

O programa usa o .NET Framework do Windows x64. Não precisa instalar Python ou Git nem entrar no GitHub. O executável não tem assinatura digital. Baixe pelo link deste projeto e confira o SHA-256 na página da versão.

### Conectar o iPad

Para enviar arquivos, o Windows precisa reconhecer o iPad. Instale os componentes USB da Apple, conecte só um iPad e desbloqueie a tela. Se aparecer **Confiar**, confirme no aparelho. No Quadro, clique em **Sincronizar** ou pressione **F5**.

O envio direto ao iBooks foi testado em iOS 8.4.1. Em outras versões, a estrutura da biblioteca pode mudar. Faça uma cópia dos seus PDFs antes de usar. Ele depende de um catálogo local de PDFs já existente. Para receber vídeos, instale o VLC no iPad.

## Enviar arquivos

1. Arraste os arquivos para a janela ou clique em **Adicionar**.
2. Na **Fila de envio**, confira o título e o formato. Para numerar uma coleção, preencha **Nome da série**, escolha o primeiro número e clique em **Numerar**. A ordem segue a fila.
3. Clique no botão de envio. Deixe o cabo conectado até a fila terminar.

Se preferir converter agora e enviar depois, clique em **Salvar no PC**. O resultado fica em `Downloads\Para o iPad` e aparece em **Neste PC**. O Quadro mantém o original. No envio direto, usa uma pasta temporária e reserva pelo menos 500 MB livres no iPad.

![Fila com exemplos de arquivos e títulos editáveis](docs/fila.png)

### HQs e mangás

O Quadro converte PDF, CBZ, CBR, ZIP e RAR em PDF. Os arquivos compactados precisam conter imagens. Para CBR e RAR, instale o 7-Zip na pasta padrão do Windows.

O formato define qual metade de uma página dupla aparece primeiro. **HQ** começa pela esquerda e **Mangá** pela direita. Confira a sugestão na fila. Para mudar a ordem depois da conversão, comece de novo pelo original.

**PDF leve** limita a página a 1.024 pixels. Deixe a opção desmarcada se costuma ampliar os balões.

### Vídeos com legenda

O Quadro aceita MP4, MKV, AVI, MOV, M4V e WebM. O resultado é um MP4 com vídeo H.264 e áudio AAC, quando há áudio.

Para escolher a legenda, adicione o vídeo e o arquivo SRT, ASS, SSA ou VTT juntos. Se enviar vários episódios, use nomes como `Episódio 01.mkv` e `Episódio 01.srt`. O Quadro também procura legendas no vídeo e na mesma pasta, com preferência pelo português.

A legenda passa a fazer parte da imagem. Para trocar o idioma, converta o original novamente. Um MP4 já preparado em **Neste PC** pode ser enviado sem outra conversão.

## Organizar a biblioteca

Use **Ctrl+F** para buscar um título. O botão ao lado da ordenação alterna entre capas e lista.

### Capas

O Quadro usa a primeira página do PDF como capa. Em **Vídeos** e **Neste PC**, procura primeiro o pôster embutido no arquivo. Se não encontrar, compara algumas cenas e escolhe uma com mais detalhes, evitando telas escuras. A busca funciona sem internet e não envia títulos ou imagens para serviços externos.

As capas do iPad aparecem em segundo plano. Você já pode navegar enquanto elas carregam. Se tirar o cabo antes do fim, clique em **Sincronizar** quando conectar o iPad de novo.

As miniaturas do iPad ficam em `%LOCALAPPDATA%\Quadro\Capas` no Windows. Para liberar o espaço, feche o Quadro e apague essa pasta. As imagens voltam na próxima sincronização. Se não der para ler a imagem de um arquivo, a biblioteca continua mostrando o título.

**Renomear um PDF.** Depois do primeiro envio, abra o iBooks no iPad e espere a capa aparecer na coleção **PDFs**. Dê dois cliques no botão Início e deslize o iBooks para cima. No Quadro, clique na capa, escolha **Renomear** e salve. O título muda sem substituir o PDF nem apagar os marcadores.

Se a capa ainda não apareceu no iPad, o iBooks precisa terminar o registro. Abra o livro na biblioteca, feche o iBooks pelo seletor e clique em **Tentar novamente** no Quadro. Se você alterou o nome em outro lugar, clique em **Sincronizar** antes de editar.

A edição de títulos usa um [componente instalado no iPad](ios8/) com jailbreak, SQLite e os utilitários básicos do Cydia. Ele roda como usuário `mobile` quando recebe um pedido local. O envio de PDFs funciona sem esse componente. A atualização do Windows não o instala no iPad.

**Vídeos.** Clique em um vídeo para renomear ou excluir. A extensão é preservada. O VLC pode continuar mostrando o título gravado nos metadados do vídeo.

**Excluir um livro.** Apague o PDF pelo próprio iBooks. Em **Vídeos** e **Pasta Leitura**, a exclusão pelo Quadro é permanente e exige confirmação.

**Pasta Leitura.** É a pasta antiga de PDFs do iPad. Se o iBooks estiver disponível, ela só aparece quando tem arquivos. **Copiar para o iBooks** preserva a cópia antiga. Se o envio direto estiver indisponível, use o Filza para abrir o PDF em `/var/mobile/Media/Leitura` e escolha **Abrir no iBooks**.

## Ler pelo Wi-Fi

No PC, clique no ícone de Wi-Fi em **Neste PC** ou **iBooks**. Selecione os PDFs e informe o IP do iPad. No Safari, abra o endereço que aparece na janela. Para guardar uma cópia, toque em **PDF para iBooks** e depois em **Abrir no iBooks**.

Mantenha o PC ligado e a janela aberta durante a leitura. O Safari lembra a página enquanto o endereço do PC e os dados do navegador forem mantidos. O compartilhamento usa HTTP na porta 8098 e aceita o IP informado. Use apenas uma rede privada e feche a janela ao terminar.

## Atualizações e privacidade

O Quadro consulta a versão mais recente no GitHub ao abrir. Você também pode clicar no número da versão e escolher **Atualizar agora**. O programa verifica o tamanho e o SHA-256 do ZIP, testa a nova versão e tenta restaurar a anterior em caso de falha. Termine os envios antes de atualizar.

A biblioteca, as conversões e as capas funcionam sem internet. Os títulos, as capas e os arquivos da coleção ficam nos seus dispositivos. A leitura pelo Wi-Fi só começa quando você solicita o compartilhamento.

A instalação usa o Python de python.org e os pacotes do PyPI listados em [windows.lock](windows.lock). O Quadro confere cada download pelo SHA-256. Essas conexões e a consulta de versões usam HTTPS e expõem o endereço de rede ao serviço consultado, como em qualquer download.

Para desinstalar, feche o Quadro e remova a pasta extraída. Para liberar o espaço das miniaturas e bibliotecas, remova também as subpastas `Capas` e `Bibliotecas` em `%LOCALAPPDATA%\Quadro` quando nenhuma outra cópia estiver em uso. Os arquivos convertidos ficam em uma pasta separada.

## Desenvolvimento

No Windows x64, use Python 3.14 e o compilador C# do .NET Framework 4.x. Na pasta do projeto, execute no PowerShell

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m unittest discover
.venv/Scripts/python.exe app.py
```

Para criar o ZIP em uma pasta nova, execute `.venv/Scripts/python.exe pacotes.py dist`. O teste `Quadro.exe --verificar` confere a interface e o conversor. Para testar com um iPad conectado, acrescente `--exigir-usb`. As opções `--exigir-capas` e `--exigir-videos` verificam bibliotecas com pelo menos um PDF e um vídeo, respectivamente.

## Licença

O Quadro é distribuído sob a [GNU AGPL v3 ou posterior](LICENSE), sem garantia. O [código da versão 0.4.0](https://github.com/xdsavio/quadro/tree/v0.4.0) inclui os fontes do inicializador e do atualizador para Windows.

Os componentes baixados separadamente têm licenças próprias. Consulte [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html), [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html), [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), [PyAV](https://github.com/PyAV-Org/PyAV), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) e [FFmpeg](https://ffmpeg.org/legal.html). O ZIP do Quadro não inclui essas bibliotecas.
