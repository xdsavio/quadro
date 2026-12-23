# Quadro Reader 0.8.0 para iPad

Leitor de PDFs em tela cheia para iPad 2 com iOS 8.4.1 e jailbreak. Funciona offline, em retrato, e mantém o progresso separado do iBooks.

O [pacote ARMv7 da versão 0.8.0](https://github.com/xdsavio/quadro/releases/download/v0.8.0/QuadroReader-0.8.0-armv7-sem-assinatura.zip) é uma compilação experimental sem assinatura. O ZIP contém a pasta .app para desenvolvedores. Para usá-la no aparelho, é necessário assinar o aplicativo e ter acesso às pastas de leitura. A instalação do Quadro no Windows não instala o Reader no iPad.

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
