// Vídeos públicos. Sem WebView, cookies, login ou execução do HTML retornado.
- (void)showVideos{
    if(_videos)return;
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    _videos=[[UIView alloc] initWithFrame:self.view.bounds];
    _videos.backgroundColor=paper();
    [self.view addSubview:_videos];
    CGFloat w=_videos.bounds.size.width;
    UILabel *heading=caption(_videos,CGRectMake(26,8,w-220,66),@"Vídeos",34,ink());
    heading.font=[UIFont boldSystemFontOfSize:34];
    UIButton *back=button(_videos,CGRectMake(w-165,12,146,56),@"‹ Biblioteca",self,@selector(closeVideos));
    [back setTitleColor:rust() forState:UIControlStateNormal];
    _query=[[UITextField alloc] initWithFrame:CGRectMake(26,88,w-194,50)];
    _query.placeholder=@"Buscar vídeos públicos";
    _query.borderStyle=3;_query.returnKeyType=6;
    _query.delegate=(id)self;
    [_videos addSubview:_query];
    UIButton *search=button(_videos,CGRectMake(w-154,88,128,50),@"Buscar",self,@selector(searchVideos));
    search.backgroundColor=rust();search.layer.cornerRadius=9;
    [search setTitleColor:[UIColor whiteColor] forState:UIControlStateNormal];
    UILabel *info=caption(_videos,CGRectMake(26,145,w-52,48),
        @"Ao buscar, você envia o termo ao MinkVidious, um serviço independente. Toque em um resultado para assistir no VLC em 360p.",15,muted());
    info.font=[UIFont systemFontOfSize:15];
    _videoStatus=caption(_videos,CGRectMake(26,191,w-52,40),@"",16,rust());
    _networkNote=caption(_videos,CGRectMake(26,230,w-256,64),@"",15,rust());
    _networkNote.font=[UIFont systemFontOfSize:15];
    _legacyButton=button(_videos,CGRectMake(w-224,239,198,46),@"Usar HTTP",self,@selector(toggleLegacy));
    [_legacyButton setTitleColor:rust() forState:UIControlStateNormal];
    NSUserDefaults *prefs=[NSUserDefaults standardUserDefaults];
    NSString *key=@"QuadroVideoPreferHTTPS";
    // A edição local anterior usava HTTP mesmo sem uma escolha gravada.
    if(![prefs objectForKey:key] &&
       [[NSFileManager defaultManager] fileExistsAtPath:@"/Applications/QuadroReader.app/VideoHTTP.default"]){
        [prefs setBool:NO forKey:key];
        [prefs synchronize];
    }
    _legacy=[prefs objectForKey:key] && ![prefs boolForKey:key];
    [self updateVideoMode];
}
- (void)updateVideoMode{
    [_legacyButton setTitle:_legacy?@"Usar HTTPS":@"Usar HTTP" forState:UIControlStateNormal];
    _networkNote.text=_legacy?@"HTTP ativo. A rede pode ver e alterar buscas e vídeos. Esta escolha fica salva no iPad.":@"HTTPS ativo. Se usar HTTP, a rede poderá ver e alterar buscas e vídeos. A escolha fica salva.";
}
- (void)toggleLegacy{
    _legacy=!_legacy;
    NSUserDefaults *prefs=[NSUserDefaults standardUserDefaults];
    [prefs setBool:!_legacy forKey:@"QuadroVideoPreferHTTPS"];
    [prefs synchronize];
    [self updateVideoMode];
    if([[_query.text stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]] length]){
        [self searchVideos];
    }else{
        [self stopSearch];
        [_results removeFromSuperview];_results=nil;_codes=nil;
        _videoStatus.text=@"";
    }
}
- (void)stopSearch{
    NSURLConnection *old=_request;_request=nil;
    [old cancel];_response=nil;
}
- (void)closeVideos{
    [self stopSearch];
    _networkNote=nil;_legacyButton=nil;_legacy=NO;
    _query.delegate=nil;[_query resignFirstResponder];
    [_videos removeFromSuperview];_videos=nil;_query=nil;_results=nil;_codes=nil;_videoStatus=nil;
    [self loadCover];
}
- (BOOL)textFieldShouldReturn:(UITextField*)field{[self searchVideos];return YES;}
- (void)searchVideos{
    [self stopSearch];
    [_results removeFromSuperview];_results=nil;_codes=nil;
    NSString *q=[_query.text stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
    if(!q.length || q.length>160){_videoStatus.text=@"Digite um termo com até 160 caracteres.";return;}
    [_query resignFirstResponder];
    NSString *term=[q stringByAddingPercentEncodingWithAllowedCharacters:[NSCharacterSet alphanumericCharacterSet]];
    NSString *endpoint=_legacy?@"http://inv.muellers-software.org/search?q=%@":@"https://inv.muellers-software.org/search?q=%@";
    NSURL *url=[NSURL URLWithString:[NSString stringWithFormat:endpoint,term]];
    if(!url){_videoStatus.text=@"Confira o termo de busca.";return;}
    NSMutableURLRequest *req=[NSMutableURLRequest requestWithURL:url cachePolicy:1 timeoutInterval:25.0];
    req.HTTPShouldHandleCookies=NO;
    _response=[NSMutableData data];_videoStatus.text=@"Buscando…";
    _request=[[NSURLConnection alloc] initWithRequest:req delegate:self];
    if(!_request)_videoStatus.text=@"Não foi possível iniciar a busca.";
}
- (NSURLRequest*)connection:(NSURLConnection*)c willSendRequest:(NSURLRequest*)req redirectResponse:(NSURLResponse*)redirect{
    return redirect?nil:req;
}
- (void)connection:(NSURLConnection*)c didReceiveResponse:(NSURLResponse*)r{
    if(c!=_request)return;
    if(![r isKindOfClass:[NSHTTPURLResponse class]] || [(NSHTTPURLResponse*)r statusCode]!=200){
        [self stopSearch];_videoStatus.text=@"Busca indisponível. Tente novamente mais tarde.";
    }
}
- (void)connection:(NSURLConnection*)c didReceiveData:(NSData*)data{
    if(c!=_request)return;
    if(data.length>1048576-_response.length){[self stopSearch];_videoStatus.text=@"A resposta excedeu o limite.";return;}
    [_response appendData:data];
}
- (void)connection:(NSURLConnection*)c didFailWithError:(NSError*)error{
    if(c!=_request)return;
    [self stopSearch];
    if(!_legacy && error.code==-1200){
        _videoStatus.text=@"Falha no HTTPS (-1200). Use HTTP só em uma rede de confiança.";
        return;
    }
    _videoStatus.text=[NSString stringWithFormat:@"Falha de conexão com o MinkVidious (%ld).",(long)error.code];
}
- (void)connectionDidFinishLoading:(NSURLConnection*)c{
    if(c!=_request)return;
    NSString *html=[[NSString alloc] initWithData:_response encoding:4];
    _request=nil;_response=nil;
    if(!html){_videoStatus.text=@"Resposta inválida.";return;}
    NSString *pattern=@"href=\"/watch[?]v=([A-Za-z0-9_-]{11})\"[^>]{0,160}>([^<]{1,512})</a>";
    NSRegularExpression *regex=[NSRegularExpression regularExpressionWithPattern:pattern options:0 error:nil];
    NSArray *matches=[regex matchesInString:html options:0 range:NSMakeRange(0,html.length)];
    CGFloat w=_videos.bounds.size.width;
    CGFloat top=302;
    _results=[[UIScrollView alloc] initWithFrame:CGRectMake(0,top,w,_videos.bounds.size.height-top)];
    [_videos addSubview:_results];_codes=[NSMutableArray array];
    for(NSUInteger i=0;i<matches.count && _codes.count<40;i++){
        NSTextCheckingResult *m=matches[i];
        NSString *code=[html substringWithRange:[m rangeAtIndex:1]];
        NSString *name=[html substringWithRange:[m rangeAtIndex:2]];
        name=[name stringByReplacingOccurrencesOfString:@"&amp;" withString:@"&"];
        name=[name stringByReplacingOccurrencesOfString:@"&#39;" withString:@"'"];
        name=[name stringByReplacingOccurrencesOfString:@"&quot;" withString:@"\""];
        name=[name stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
        if(!name.length)continue;
        CGFloat y=84*_codes.count;
        UIView *card=[[UIView alloc] initWithFrame:CGRectMake(26,y,w-52,74)];
        card.backgroundColor=[UIColor whiteColor];card.layer.cornerRadius=9;
        [_results addSubview:card];
        caption(card,CGRectMake(16,1,w-191,72),name,17,ink());
        caption(card,CGRectMake(w-149,0,92,74),@"▶  VLC",16,rust());
        button(card,card.bounds,@"",self,@selector(playVideo:)).tag=_codes.count;
        [_codes addObject:code];
    }
    _results.contentSize=CGSizeMake(w,84*_codes.count);
    _videoStatus.text=_codes.count?@"Resultados":@"Nenhum vídeo disponível para esta busca.";
}
- (void)playVideo:(UIButton*)sender{
    if(sender.tag<0 || (NSUInteger)sender.tag>=_codes.count)return;
    NSString *code=_codes[sender.tag];
    // Só o identificador de 11 caracteres vem da busca. Host e ação são fixos.
    NSString *stream=_legacy?
        @"vlc-x-callback://x-callback-url/stream?url=http%%3A%%2F%%2Finv.muellers-software.org%%2Fproxy%%2F%@%%2Fmerged%%3Fq%%3Dlow":
        @"vlc-x-callback://x-callback-url/stream?url=https%%3A%%2F%%2Finv.muellers-software.org%%2Fproxy%%2F%@%%2Fmerged%%3Fq%%3Dlow";
    NSString *link=[NSString stringWithFormat:stream,code];
    BOOL ok=[[UIApplication sharedApplication] openURL:[NSURL URLWithString:link]];
    _videoStatus.text=ok?@"Resultados":@"Instale uma versão compatível do VLC para abrir o vídeo.";
}
