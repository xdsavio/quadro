# Quadro Reader 0.9.1 para iPad

Leitor de PDFs em tela cheia para iPad 2 com iOS 8.4.1 e jailbreak. Funciona offline, em retrato, e mantém o progresso separado do iBooks.

## Instalação pelo Windows

Para instalar ou atualizar o Reader pelo Windows, use o botão **Quadro Reader** acima de **Sincronizar**. O instalador aceita o iPad 2 Wi-Fi (iPad2,1) com iOS 8.4.1 e jailbreak já configurado. O iBooks continua disponível sem o Reader.

No PC, instale os componentes USB da Apple e o Cliente OpenSSH do Windows. No iPad, o OpenSSH precisa estar ativo e os comandos `ldid`, `uicache`, `tar`, `sha256sum`, `grep`, `su` e os utilitários básicos do sistema precisam estar disponíveis.

1. Feche o Reader pelo seletor de aplicativos do iPad. Conecte o cabo, desbloqueie o iPad e clique em **Sincronizar** no Quadro.
2. Clique em **Quadro Reader** e escolha **Instalar** ou **Atualizar**. Se já tiver a versão correspondente, o Quadro avisa e encerra a consulta.
3. Na primeira conexão, confira a identificação do aparelho no OpenSSH antes de aceitar. Se a identificação mudar, interrompa e verifique o motivo. Digite a senha de root apenas no prompt do OpenSSH. Os caracteres ficam invisíveis.
4. Mantenha o cabo conectado até o Quadro confirmar a versão. Abra o Reader pelo ícone no iPad.

O Windows baixa o [pacote ARMv7 sem assinatura](https://github.com/xdsavio/quadro/releases/download/v0.9.1/QuadroReader-0.9.1-armv7-sem-assinatura.zip) do GitHub e compara o SHA-256 com o valor incluído no Quadro. O próprio iPad cria uma assinatura local com o ldid e registra o app. Não há certificado da Apple no ZIP. O Quadro não faz jailbreak, não guarda a senha e não precisa da conta Apple. O OpenSSH mantém a identificação do aparelho em `%LOCALAPPDATA%\Quadro\SSH\known_hosts` no PC.

O instalador troca somente a pasta do aplicativo e tenta restaurar a anterior se o registro falhar. No próximo uso, confira a versão pelo mesmo botão. Uma atualização do Quadro no PC não inicia automaticamente a instalação no iPad.

Ao atualizar pelo Quadro 0.9.1, o instalador reconhece a edição local 0.9.0 que usava HTTP por padrão. Se ainda não houver uma escolha salva, o Reader mantém HTTP. Uma escolha já gravada no iPad tem prioridade. A versão pública 0.9.0 continua com HTTPS até você escolher outro modo.

## Vídeos

No iPad, abra **Quadro Reader → Vídeos**, digite o nome do vídeo e toque em **Buscar**. Toque no título para abrir o MP4 de 360p no VLC. O PC pode ficar desligado.

O Reader salva o modo de conexão no iPad. Novas instalações usam HTTPS. Para mudar, toque em **Usar HTTP** ou **Usar HTTPS**. Se houver texto no campo, a busca será repetida no modo escolhido.

Se aparecer o erro `-1200`, use HTTP somente em uma rede de confiança. Nesse modo, a rede pode ler ou alterar a busca e o vídeo. Evite dados pessoais. Volte para HTTPS pelo mesmo botão quando quiser.

A busca de vídeos públicos do YouTube usa o [MinkVidious](https://inv.muellers-software.org/), um serviço independente que recebe o termo pesquisado, o endereço de rede e o pedido de reprodução. Use sem login. A disponibilidade depende do serviço e de cada vídeo. Links abertos no Safari continuam com o comportamento normal do navegador.

A busca é opcional. O Reader só consulta o serviço quando você pesquisa. A reprodução exige uma versão do VLC que aceite o comando de transmissão por link, como a 2.9.0. PDFs locais continuam disponíveis sem conexão.

## Biblioteca e controles

O leitor procura PDFs em /var/mobile/Media/Leitura e nos registros locais de Books/Purchases/Purchases.plist. O acesso depende das permissões no aparelho. O leitor preserva o catálogo do iBooks. O arquivo /var/mobile/Media/Leitura/.quadro-reader.json contém os identificadores, as páginas e a direção de leitura. O Windows consulta esses dados sem editar os marcadores.

- Toque em uma capa ou em **Continuar lendo**. O livro abre em tela cheia.
- Para avançar numa HQ, deslize para a esquerda ou toque na lateral direita. No modo **Mangá**, deslize para a direita ou toque na lateral esquerda.
- Toque no centro para mostrar os controles. Arraste a barra inferior para pular para outra página.
- **Página toda** mostra a folha inteira. **Largura** reduz as margens brancas e pretas na tela. Deslize para cima para ler o rodapé de uma página alta. O PDF original fica intacto.
- Use a pinça ou o toque duplo para ampliar. Em páginas do Quadro com um único JPEG compatível, o Reader exibe a imagem original durante todo o gesto. Para as demais, o Reader redesenha a página em maior resolução e mantém o recorte. Com zoom, arrastar move a imagem. Volte ao tamanho inicial para virar a página.
- Toque em **HQ** ou **Mangá** para inverter os gestos. A ordem das metades de uma página dupla é definida durante a conversão no Windows.
- Uma página é pré-carregada. O leitor libera essa imagem quando o iOS informa pouca memória.

## Compilação

A versão experimental foi compilada no Windows com o Clang do Zig 0.13.0 e o ld64 do [iOSToolchain4Win](https://github.com/coolstar/iOSToolchain4Win/tree/3a006697d7b90ef003f3ed7f92fcbc3ce4afbee8) com suas dependências do Cygwin. O script usa PySide6 para os ícones. Na raiz do projeto, use os caminhos para as ferramentas locais

```
python reader/compilar.py caminho/zig.exe caminho/ld.exe build-reader
```

O script prepara as importações de 32 bits usando as declarações mínimas de Interfaces.h. As bibliotecas provisórias ficam na pasta de objetos. O pacote final referencia as bibliotecas do sistema do iPad. A verificação estrutural cobre o formato Mach-O, a arquitetura, o destino mínimo e as referências dinâmicas. A verificação também rejeita binários que gravariam dados sobre o primeiro ponteiro de um objeto Objective-C.

Para compilar com o SDK da Apple, use um Xcode compatível com ARMv7 e o destino iOS 8.4. Compile Reader.m com ARC sem definir QUADRO_PORTABLE, usando UIKit, Foundation, QuartzCore e CoreGraphics. Mantenha Crop.h na mesma pasta.

## Compatibilidade

Abertura, leitura de um PDF do iBooks e consulta dos dois marcadores pelo Windows foram verificadas em um iPad 2 com iOS 8.4.1 e jailbreak. O acesso a essas pastas depende das permissões do aparelho. Outros modelos e versões do iOS ainda precisam de teste.
