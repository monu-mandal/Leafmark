'use client';
import {useCallback,useEffect,useRef,useState} from 'react';
import {Leaf,Search,BookOpen,Bookmark,Library,PenLine,ArrowUpRight,ArrowRight,ArrowLeft,Grid2X2,List,Menu,X,Plus,Sparkles,LogIn,LogOut,Check,ChevronDown,ChevronLeft,ChevronRight,Upload,ImagePlus,Trash2,Save,LoaderCircle,UserRound,BookOpenText,Sun,Moon} from 'lucide-react';

const genres=['Adventure','Fantasy','Literary','Mystery','Romance','Science fiction','Sports','Travel','Other'];
const coverFiles=new Set(['blue-hour','borrowed-sky','northbound','quiet-stand','second-sunrise']);
const errorText=body=>Array.isArray(body?.detail)?body.detail.map(v=>v.msg).join('; '):body?.detail||'Something went wrong.';
async function api(path,options={}){
  const headers={'X-Leafmark':'1',...options.headers};
  let body=options.body;
  if(body!==undefined && !(body instanceof FormData)){
    headers['Content-Type']='application/json';
    body=JSON.stringify(body);
  }
  const res=await fetch('/api'+path,{...options,headers,body,cache:'no-store'});
  if(!res.ok){let err;try{err=await res.json()}catch{} throw new Error(errorText(err));}
  return res.json();
}
function Cover({book,large=false}){
  let src=book.cover_url || (coverFiles.has(book.cover_style)?'/covers/'+book.cover_style+'.jpg':null);
  return <div className={'cover '+(large?'large ':'')+'style-'+(book.cover_style||'default')}>
    {src?<img src={src} alt={'Cover of '+book.title}/>:<div className="typographic-cover"><span>{book.genre}</span><i>{book.cover_style==='paper'?'◒':book.cover_style==='rain'?'✦':book.cover_style==='ferry'?'≈':book.cover_style==='mirik'?'◇':'❧'}</i><strong>{book.title}</strong><small>{book.author}</small></div>}
  </div>
}
function Spinner(){return <span className="spinner" aria-label="Loading"><LoaderCircle size={20}/></span>}
function Empty({title,body,action}){return <div className="empty"><BookOpenText size={36} strokeWidth={1.4}/><h3>{title}</h3><p>{body}</p>{action}</div>}
function BookCard({book,onOpen,onSave,list=false}){
  return <article className={'book-card '+(list?'list-card':'')}>
    <button className="cover-button" onClick={()=>onOpen(book)} aria-label={'Open '+book.title}><Cover book={book}/></button>
    <div className="book-info">
      <span className="eyebrow">{book.genre}{book.progress!==null&&book.progress!==undefined?' · Chapter '+(book.progress+1):''}</span>
      <button className="book-title" onClick={()=>onOpen(book)}>{book.title}</button>
      <span className="book-author">{book.author}</span>
      {list&&<p>{book.description}</p>}
      {book.reason&&<small className="reason">{book.reason}</small>}
    </div>
    {onSave&&<button className={'icon-button bookmark '+(book.saved?'selected':'')} onClick={()=>onSave(book)} aria-label={book.saved?'Remove '+book.title+' from shelf':'Save '+book.title+' to shelf'} title={book.saved?'Remove from shelf':'Save to shelf'}><Bookmark size={19} fill={book.saved?'currentColor':'none'}/></button>}
  </article>
}
function AuthModal({mode,onClose,onSigned,onMode}){
  const [name,setName]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const signup=mode==='signup';
  const submit=async e=>{e.preventDefault();setBusy(true);setError('');try{const data=await api('/auth/'+(signup?'signup':'login'),{method:'POST',body:{email,password,...(signup?{name}:{})}});onSigned(data.user)}catch(err){setError(err.message)}finally{setBusy(false)}};
  return <div className="modal-backdrop" onClick={onClose}><section role="dialog" aria-modal="true" aria-labelledby="auth-heading" className="modal" onClick={e=>e.stopPropagation()}>
    <button className="icon-button modal-close" onClick={onClose} aria-label="Close"><X/></button>
    <div className="logo-mark"><Leaf size={24}/></div>
    <h2 id="auth-heading">{signup?'Begin your story':'Welcome back'}</h2><p>{signup?'Create an account to save books and publish stories.':'Sign in to access your shelf and Author Studio.'}</p>
    <form onSubmit={submit}>
      {signup&&<label>Name<input value={name} onChange={e=>setName(e.target.value)} required maxLength={80} autoComplete="name" autoFocus/></label>}
      <label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)} required autoComplete="email" autoFocus={!signup}/></label>
      <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={signup?8:1} maxLength={128} autoComplete={signup?'new-password':'current-password'}/></label>
      {error&&<p role="alert" className="error">{error}</p>}
      <button className="primary wide" disabled={busy}>{busy?<Spinner/>:signup?'Create account':'Sign in'}</button>
    </form>
    <div className="auth-switch">{signup?'Already have an account?':'New to Leafmark?'} <button onClick={()=>{setError('');onMode(signup?'login':'signup')}}>{signup?'Sign in':'Create account'}</button></div>
  </section></div>
}

export default function Home(){
  const [view,setView]=useState('library'),[user,setUser]=useState(null),[config,setConfig]=useState({genres}),[auth,setAuth]=useState(null),[pendingView,setPendingView]=useState(null);
  const [query,setQuery]=useState(''),[submitted,setSubmitted]=useState(''),[genre,setGenre]=useState(''),[sort,setSort]=useState('recent'),[list,setList]=useState(false),[books,setBooks]=useState([]),[recommended,setRecommended]=useState([]),[continuing,setContinuing]=useState([]),[loading,setLoading]=useState(true),[error,setError]=useState(''),[notice,setNotice]=useState('');
  const [activeBook,setActiveBook]=useState(null),[draftId,setDraftId]=useState(null),[drafts,setDrafts]=useState([]),[refresh,setRefresh]=useState(0),[navOpen,setNavOpen]=useState(false);
  const [dirty,setDirty]=useState(false);
  useEffect(()=>{if(!dirty)return;const warn=e=>{e.preventDefault();e.returnValue='';};window.addEventListener('beforeunload',warn);return()=>window.removeEventListener('beforeunload',warn)},[dirty]);
  const notify=useCallback(msg=>{setNotice(msg);},[]);
  useEffect(()=>{if(!notice)return;const t=setTimeout(()=>setNotice(''),3500);return()=>clearTimeout(t)},[notice]);
  useEffect(()=>{api('/me').then(v=>setUser(v.user)).catch(()=>{});api('/config').then(setConfig).catch(()=>{})},[]);
  const navigate=(target)=>{
    if(dirty&&!window.confirm('You have unsaved draft changes. Leave without saving?'))return;
    if(['shelf','studio'].includes(target)&&!user){setPendingView(target);setAuth('login');return;}
    setDirty(false);setError('');setView(target);setDraftId(null);setActiveBook(null);setNavOpen(false);
  };
  const doSearch=e=>{e?.preventDefault();if(dirty&&!window.confirm('Leave your unsaved draft?'))return;setDirty(false);setView('library');setSubmitted(query.trim());setGenre('');setActiveBook(null);setDraftId(null);};
  useEffect(()=>{
    let valid=true;
    if(!['library','shelf','studio'].includes(view))return;
    setLoading(true);setError('');
    const load=async()=>{
      try{
        if(view==='studio'){
          const records=await api('/drafts');if(valid)setDrafts(records);
        }else if(view==='shelf'){
          const [saved,progress]=await Promise.all([api('/shelf'),api('/continue')]);if(valid){setBooks(saved);setContinuing(progress)}
        }else{
          const params=new URLSearchParams({q:submitted,genre,sort});
          const records=await api('/books?'+params);
          if(valid)setBooks(records);
          if(user&&!submitted&&!genre){
            const [rec,progress]=await Promise.all([api('/recommendations'),api('/continue')]);
            if(valid){setRecommended(rec.filter(b=>b.reason!=='Discover the library'));setContinuing(progress)}
          }else if(valid){setRecommended([]);setContinuing([])}
        }
      }catch(err){if(valid)setError(err.message)}finally{if(valid)setLoading(false)}
    };load();return()=>{valid=false};
  },[view,user,submitted,genre,sort,refresh]);
  const onSigned=u=>{setUser(u);setAuth(null);if(pendingView){setView(pendingView);setPendingView(null)}notify('Welcome, '+u.name+'!')};
  const onLogout=async()=>{if(dirty&&!window.confirm('Leave your unsaved draft?'))return;try{await api('/auth/logout',{method:'POST'});setUser(null);setView('library');setDirty(false);setDraftId(null);setActiveBook(null);notify('Signed out.')}catch(err){notify(err.message)}};
  const open=async book=>{try{setActiveBook(await api('/books/'+book.id));setView('reader');setDirty(false);setError('');window.scrollTo(0,0)}catch(err){notify(err.message)}};
  const toggleSave=async book=>{
    if(!user){setPendingView(null);setAuth('login');return;}
    try{const r=await api('/books/'+book.id+'/save',{method:book.saved?'DELETE':'PUT'});
      const update=items=>items.map(b=>b.id===book.id?{...b,saved:r.saved}:b);
      setBooks(items=>view==='shelf'&&!r.saved?items.filter(b=>b.id!==book.id):update(items));setRecommended(update);setContinuing(update);
      setActiveBook(b=>b?.id===book.id?{...b,saved:r.saved}:b);notify(r.saved?'Added to My Shelf':'Removed from My Shelf');if(view==='library')setRefresh(n=>n+1);
    }catch(err){notify(err.message)}
  };
  const createDraft=async()=>{try{const d=await api('/drafts',{method:'POST'});setDraftId(d.id);setView('editor');setDirty(false)}catch(err){notify(err.message)}};
  const resetSearch=()=>{setQuery('');setSubmitted('');setGenre('');};
  const navItems=[['library','Discover',Library],['shelf','My Shelf',Bookmark],['studio','Author Studio',PenLine]];
  return <div className="app-shell">
    <header className="topbar">
      <button className="brand" onClick={()=>{navigate('library');resetSearch()}}><span className="logo-mark"><Leaf size={23}/></span><span>Leafmark<span className="brand-dot">.</span></span></button>
      <nav className={'nav '+(navOpen?'nav-open':'')} aria-label="Main navigation">
        {navItems.map(([id,label,Icon])=><button key={id} className={(view===id||(id==='studio'&&view==='editor'))?'nav-link active':'nav-link'} onClick={()=>navigate(id)}><Icon size={18}/>{label}</button>)}
      </nav>
      <div className="header-actions">{user?<><span className="profile"><span>{user.name.slice(0,1).toUpperCase()}</span>{user.name.split(' ')[0]}</span><button aria-label="Sign out" title="Sign out" className="icon-button" onClick={onLogout}><LogOut size={19}/></button></>:<><button className="text-button sign-in" onClick={()=>{setPendingView(null);setAuth('login')}}>Sign in</button><button className="primary join-button" onClick={()=>{setPendingView(null);setAuth('signup')}}>Join Leafmark</button></>}<button className="icon-button mobile-menu" aria-label="Toggle navigation" onClick={()=>setNavOpen(v=>!v)}><Menu/></button></div>
    </header>
    {notice&&<div role="status" className="toast"><Check size={17}/>{notice}<button aria-label="Dismiss message" onClick={()=>setNotice('')}><X size={16}/></button></div>}
    <main>
      {view==='library'&&<>
        {!submitted&&!genre&&<section className="hero">
          <div className="hero-copy"><h1>Find a story,<br/> <em>not just a title.</em></h1><p>Remember a scene, a feeling, or a fragment of a story? Describe it. Leafmark helps you discover the book behind the memory.</p><form className="searchbar" onSubmit={doSearch}><Search size={21}/><input aria-label="Search by scene or title" placeholder="A mysterious journey through snowy mountains…" value={query} onChange={e=>setQuery(e.target.value)} maxLength={300}/><button className="primary">Search <ArrowRight size={16}/></button></form><button className="example-query" onClick={()=>{setQuery('A mysterious journey through snowy mountains');setSubmitted('A mysterious journey through snowy mountains');setGenre('')}}>Try: “A mysterious journey through snowy mountains” <ArrowUpRight size={13}/></button></div>
          <div className="hero-art"><img src="/hero.jpg" alt="A young traveler stands before a warmly lit cottage in a foggy mountain valley"/></div>
        </section>}
        {(submitted||genre)&&<section className="search-results-heading"><button className="text-button" onClick={resetSearch}><ArrowLeft size={17}/> Discover</button><h1>{submitted?'Search results':genre}</h1><form className="searchbar" onSubmit={doSearch}><Search size={20}/><input aria-label="Search books" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Describe a scene or enter a title" maxLength={300}/><button type="button" className="icon-button" aria-label="Clear search" onClick={resetSearch}><X size={19}/></button><button className="primary">Search</button></form>{submitted&&<p>Best matches for “{submitted}”</p>}</section>}
        <div className="catalog container">
          {error&&<div className="error-banner" role="alert">{error} <button onClick={()=>setRefresh(n=>n+1)}>Retry</button></div>}
          {!submitted&&!genre&&continuing.length>0&&<section className="section"><div className="section-heading"><div><h2>Continue reading</h2><p>Pick up where you left off.</p></div></div><div className="book-grid small-grid">{continuing.slice(0,4).map(b=><BookCard key={b.id} book={b} onOpen={open} onSave={toggleSave}/>)}</div></section>}
          {!submitted&&!genre&&recommended.length>0&&<section className="section"><div className="section-heading"><div><h2>For your next chapter</h2><p>Suggestions based on your reading history and similar shelves.</p></div><Sparkles className="subtle-icon" size={24}/></div><div className="book-grid small-grid">{recommended.slice(0,4).map(b=><BookCard key={b.id} book={b} onOpen={open} onSave={toggleSave}/>)}</div></section>}
          <section className="section"><div className="section-heading"><div><h2>{submitted?'Best matches':'Explore the collection'}</h2>{submitted&&<p>{config.embedding==='hash'?'Ranked by keyword vectors and exact-text matches.':'Ranked by meaning, with an exact-text match bonus.'}</p>}</div><div className="view-tools"><span>{loading?'…':books.length+' titles'}</span><select aria-label="Sort books" value={sort} onChange={e=>setSort(e.target.value)} disabled={!!submitted}><option value="recent">Recently added</option><option value="title">Title A–Z</option></select><div className="view-toggle"><button className={!list?'selected':''} onClick={()=>setList(false)} aria-label="Grid view"><Grid2X2 size={17}/></button><button className={list?'selected':''} onClick={()=>setList(true)} aria-label="List view"><List size={19}/></button></div></div></div>
          <div className="genre-filter" aria-label="Filter by genre"><button className={!genre?'active':''} onClick={()=>setGenre('')}>All genres</button>{config.genres.map(g=><button key={g} className={genre===g?'active':''} onClick={()=>setGenre(g)}>{g}</button>)}</div>
          {loading?<div className="empty"><Spinner/><p>Finding stories…</p></div>:books.length?<div className={list?'book-list':'book-grid'}>{books.map(b=><BookCard key={b.id} book={b} onOpen={open} onSave={toggleSave} list={list}/>)}</div>:<Empty title="No stories found" body="Try a different description or genre." action={<button className="secondary" onClick={resetSearch}>Clear filters</button>}/>}
          {config.embedding==='hash'&&<p className="mode-note">Local demo • lightweight keyword-vector search. Use Docker with MiniLM for semantic retrieval.</p>}
          </section>
        </div>
      </>}
      {view==='shelf'&&<div className="container page-content"><div className="page-heading"><div><h1>My Shelf</h1><p>All the stories you want to come back to.</p></div><button className="secondary" onClick={()=>navigate('library')}>Discover more <ArrowRight size={17}/></button></div>{error&&<div className="error-banner">{error}</div>}{loading?<Spinner/>:<>{continuing.length>0&&<section className="section"><h2>Continue reading</h2><div className="book-grid">{continuing.map(b=><BookCard key={b.id} book={b} onOpen={open} onSave={toggleSave}/>)}</div></section>}<section className="section"><h2>Saved books</h2>{books.length?<div className="book-grid">{books.map(b=><BookCard key={b.id} book={b} onOpen={open} onSave={toggleSave}/>)}</div>:<Empty title="Your shelf is waiting" body="Bookmark a story to keep it here." action={<button className="primary" onClick={()=>navigate('library')}>Explore books</button>}/>}</section></>}</div>}
      {view==='studio'&&<div className="container page-content"><div className="page-heading"><div><h1>Author Studio</h1><p>Draft, revise, illustrate, and publish your original stories.</p></div><button className="primary" onClick={createDraft}><Plus size={20}/> New story</button></div>{error&&<div className="error-banner">{error}</div>}{loading?<Spinner/>:drafts.length?<div className="draft-grid">{drafts.map(d=><article key={d.id} className="draft-card"><Cover book={d}/><div><span className={'status '+d.status}>{d.status==='draft'?'Private draft':'Published'}</span><h3>{d.title}</h3><p>{d.genre}</p><small>Updated {new Date(d.updated_at).toLocaleDateString()}</small><button className="secondary" onClick={()=>d.status==='draft'?(setDraftId(d.id),setView('editor')):open(d)}>{d.status==='draft'?'Edit draft':'Read book'} <ArrowRight size={15}/></button></div></article>)}</div>:<Empty title="Every story begins somewhere" body="Start your first draft. It remains private until you publish it." action={<button className="primary" onClick={createDraft}><Plus size={18}/> Start writing</button>}/>}</div>}
      {view==='editor'&&draftId&&<Editor id={draftId} config={config} onBack={()=>navigate('studio')} onPublished={b=>{setDirty(false);setDraftId(null);setView('studio');setRefresh(n=>n+1);notify('“'+b.title+'” is now published!')}} onDeleted={()=>{setDirty(false);setDraftId(null);setView('studio');setRefresh(n=>n+1)}} onDirty={setDirty} notify={notify}/>}
      {view==='reader'&&activeBook&&<Reader book={activeBook} user={user} onBack={()=>{setActiveBook(null);setView('library');setRefresh(n=>n+1)}} onSave={()=>toggleSave(activeBook)} onLogin={()=>setAuth('login')} notify={notify}/>}
    </main>
    <footer><span className="footer-brand"><Leaf size={17}/> Leafmark.</span><span>E-book management system</span></footer>
    {auth&&<AuthModal mode={auth} onClose={()=>{setAuth(null);setPendingView(null)}} onSigned={onSigned} onMode={setAuth}/>}
  </div>
}
function Reader({book,user,onBack,onSave,onLogin,notify}){
  const [chapter,setChapter]=useState(Math.min(book.progress||0,book.chapters.length-1)),[font,setFont]=useState(19),[dark,setDark]=useState(false),[savedPosition,setSavedPosition]=useState(null);
  const scroll=useRef(null),timer=useRef(null),initial=useRef(book.progress_position||0),current=useRef(chapter),ready=useRef(false);
  const persist=useCallback(async(c,pos)=>{
    if(!user||book.status!=='published')return;
    try{await api('/books/'+book.id+'/progress',{method:'PUT',body:{chapter:c,position:pos}});setSavedPosition('Position saved')}catch(err){setSavedPosition('Could not save position')}
  },[user,book.id,book.status]);
  const position=()=>{const el=scroll.current;return el&&el.scrollHeight>el.clientHeight?el.scrollTop/(el.scrollHeight-el.clientHeight):0};
  useEffect(()=>{ready.current=false;const el=scroll.current;if(el){el.scrollTop=initial.current*(el.scrollHeight-el.clientHeight)}current.current=chapter;initial.current=0;ready.current=true},[chapter]);
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  const change=c=>{clearTimeout(timer.current);setChapter(c);persist(c,0)};
  const onScroll=()=>{if(!ready.current||!user)return;const pos=position();clearTimeout(timer.current);timer.current=setTimeout(()=>persist(current.current,pos),650)};
  const back=async()=>{clearTimeout(timer.current);await persist(chapter,position());onBack()};
  const c=book.chapters[chapter];
  return <div className={'reader-container '+(dark?'dark-reader':'')}>
    <div className="reader-toolbar"><button className="text-button" onClick={back}><ArrowLeft size={18}/> Library</button><span>{book.title}</span><div><button className="icon-button" onClick={()=>setFont(v=>Math.max(16,v-1))} aria-label="Decrease font size">A−</button><button className="icon-button" onClick={()=>setFont(v=>Math.min(26,v+1))} aria-label="Increase font size">A+</button><button className="icon-button" onClick={()=>setDark(v=>!v)} aria-label="Toggle reading theme">{dark?<Sun size={20}/>:<Moon size={20}/>}</button><button className={'icon-button '+(book.saved?'selected':'')} onClick={onSave} aria-label="Save book"><Bookmark size={20} fill={book.saved?'currentColor':'none'}/></button></div></div>
    <div className="reader-layout"><aside className="reader-aside"><Cover book={book}/><h2>{book.title}</h2><p>{book.author}</p><span className="eyebrow">CHAPTERS</span>{book.chapters.map((c,i)=><button key={i} className={chapter===i?'active':''} onClick={()=>change(i)}>{i+1}. {c.title||'Untitled chapter'}</button>)}</aside>
      <section className="reading-panel"><div className="reading-scroll" ref={scroll} onScroll={onScroll} tabIndex={0}><div className="reading-text" style={{fontSize:font}}><span className="eyebrow">CHAPTER {chapter+1} OF {book.chapters.length}</span><h1>{c.title||'Untitled chapter'}</h1>{c.text.split(/\n\s*\n/).map((p,i)=><p key={i}>{p}</p>)}{!c.text&&<p>No text yet.</p>}</div></div>
      <div className="reading-bottom"><button className="secondary" disabled={chapter===0} onClick={()=>change(chapter-1)}><ChevronLeft size={17}/> Previous</button>{user?<button className="text-button" onClick={()=>persist(chapter,position())}><Bookmark size={15}/>{savedPosition||'Save position'}</button>:<button className="text-button" onClick={onLogin}>Sign in to save progress</button>}<button className="primary" disabled={chapter===book.chapters.length-1} onClick={()=>change(chapter+1)}>Next <ChevronRight size={17}/></button></div></section>
    </div>
  </div>
}
function Editor({id,config,onBack,onPublished,onDeleted,onDirty,notify}){
  const [book,setBook]=useState(null),[chapter,setChapter]=useState(0),[busy,setBusy]=useState(''),[err,setErr]=useState(''),[prompt,setPrompt]=useState(''),[output,setOutput]=useState(''),[coverPrompt,setCoverPrompt]=useState(''),[aiBusy,setAiBusy]=useState(false),[showCover,setShowCover]=useState(false);
  const file=useRef(null),abort=useRef(null);
  useEffect(()=>{let valid=true;api('/books/'+id).then(b=>{if(valid)setBook(b)}).catch(e=>{if(valid)setErr(e.message)});return()=>{valid=false;abort.current?.abort()}},[id]);
  const update=(key,val)=>{setBook(b=>({...b,[key]:val}));onDirty(true)};
  const updateChapter=(key,val)=>{setBook(b=>({...b,chapters:b.chapters.map((c,i)=>i===chapter?{...c,[key]:val}:c)}));onDirty(true)};
  const addChapter=()=>{if(book.chapters.length>=40)return notify('Maximum 40 chapters.');update('chapters',[...book.chapters,{title:'Chapter '+(book.chapters.length+1),text:''}]);setChapter(book.chapters.length)};
  const removeChapter=()=>{if(book.chapters.length===1)return;if(!window.confirm('Remove this chapter?'))return;update('chapters',book.chapters.filter((_,i)=>i!==chapter));setChapter(Math.max(0,chapter-1))};
  const save=async()=>{const d=await api('/drafts/'+id,{method:'PUT',body:{title:book.title,genre:book.genre,description:book.description,chapters:book.chapters}});setBook(d);onDirty(false);return d};
  const saveClick=async()=>{setBusy('save');setErr('');try{await save();notify('Draft saved')}catch(e){setErr(e.message)}finally{setBusy('')}};
  const publishClick=async()=>{if(!window.confirm('Publish this story to the public library? Published stories cannot be edited in this version.'))return;setBusy('publish');setErr('');try{await save();const b=await api('/drafts/'+id+'/publish',{method:'POST'});onPublished(b)}catch(e){setErr(e.message)}finally{setBusy('')}};
  const deleteClick=async()=>{if(!window.confirm('Delete this private draft?'))return;setBusy('delete');try{await api('/drafts/'+id,{method:'DELETE'});onDeleted();notify('Draft deleted')}catch(e){setErr(e.message)}finally{setBusy('')}};
  const upload=async e=>{const f=e.target.files?.[0];if(!f)return;e.target.value='';if(f.size>5*1024*1024){setErr('Maximum cover size is 5 MB.');return;}setBusy('cover');setErr('');try{const body=new FormData();body.append('file',f);const d=await api('/drafts/'+id+'/cover',{method:'POST',body});setBook(b=>({...b,cover_url:d.cover_url,cover_style:d.cover_style}));notify('Cover saved')}catch(err){setErr(err.message)}finally{setBusy('')}};
  const genCover=async()=>{if(!coverPrompt.trim())return;setBusy('cover');setErr('');try{const d=await api('/drafts/'+id+'/generate-cover',{method:'POST',body:{prompt:coverPrompt}});setBook(b=>({...b,cover_url:d.cover_url,cover_style:d.cover_style}));notify('Generated cover saved to draft')}catch(e){setErr(e.message)}finally{setBusy('')}};
  const writing=async e=>{e.preventDefault();if(!prompt.trim()||aiBusy)return;setAiBusy(true);setOutput('');setErr('');const controller=new AbortController();abort.current=controller;
    try{const res=await fetch('/api/drafts/'+id+'/writing',{method:'POST',headers:{'Content-Type':'application/json','X-Leafmark':'1'},body:JSON.stringify({prompt,context:book.chapters[chapter].text.slice(-16000)}),signal:controller.signal});if(!res.ok)throw new Error(errorText(await res.json()));const reader=res.body.getReader();const decoder=new TextDecoder();while(true){const {done,value}=await reader.read();if(done){setOutput(v=>v+decoder.decode());break;}const text=decoder.decode(value,{stream:true});setOutput(v=>v+text)}}catch(e){if(e.name!=='AbortError')setErr(e.message)}finally{setAiBusy(false);abort.current=null}
  };
  useEffect(()=>{const handler=e=>{if(e.ctrlKey&&e.key==='s'){e.preventDefault();document.getElementById('save-draft')?.click()}};window.addEventListener('keydown',handler);return()=>window.removeEventListener('keydown',handler)},[]);
  if(!book)return <div className="container page-content"><button className="text-button" onClick={onBack}><ArrowLeft size={17}/> Author Studio</button>{err?<div className="error-banner">{err}</div>:<Spinner/>}</div>;
  return <div className="editor-page">
    <div className="editor-header"><div><button className="text-button" onClick={onBack}><ArrowLeft size={17}/> Author Studio</button><h1>{book.title||'Untitled story'} <span className="status draft">Private draft</span></h1></div><div className="editor-actions"><button className="icon-button danger" title="Delete draft" aria-label="Delete draft" onClick={deleteClick} disabled={!!busy||aiBusy}><Trash2 size={19}/></button><button id="save-draft" className="secondary" onClick={saveClick} disabled={!!busy||aiBusy}>{busy==='save'?<Spinner/>:<Save size={17}/>} Save draft</button><button className="primary" onClick={publishClick} disabled={!!busy||aiBusy}>{busy==='publish'?<Spinner/>:<Upload size={17}/>} Publish</button></div></div>
    {err&&<div role="alert" className="error-banner editor-error">{err}<button onClick={()=>setErr('')}>Dismiss</button></div>}
    <div className="editor-layout">
      <aside className="editor-sidebar">
        <h2>Book details</h2><Cover book={book}/><button className="secondary wide" onClick={()=>setShowCover(v=>!v)}><ImagePlus size={17}/> Cover artwork <ChevronDown size={14}/></button>
        {showCover&&<div className="cover-tools"><input type="file" accept="image/jpeg,image/png,image/webp" ref={file} hidden onChange={upload}/><button className="secondary wide" onClick={()=>file.current?.click()} disabled={!!busy}>Upload image</button>{config.cover_ai?<><label>Artwork prompt<textarea value={coverPrompt} onChange={e=>setCoverPrompt(e.target.value)} maxLength={1500} placeholder="Twilight lake with misty pines…"/></label><button className="primary wide" onClick={genCover} disabled={!!busy||!coverPrompt.trim()}>{busy==='cover'?<Spinner/>:<Sparkles size={16}/>} Generate cover</button></>:<small>Cloudflare AI is not configured. Upload your own artwork.</small>}</div>}
        <label>Title<input value={book.title} onChange={e=>update('title',e.target.value)} maxLength={160}/></label><label>Genre<select value={book.genre} onChange={e=>update('genre',e.target.value)}>{config.genres.map(g=><option key={g}>{g}</option>)}</select></label><label>Description<textarea rows={4} value={book.description} onChange={e=>update('description',e.target.value)} maxLength={2000}/></label>
        <div className="chapter-heading"><h2>Chapters</h2><button className="icon-button" onClick={addChapter} aria-label="Add chapter"><Plus size={19}/></button></div>{book.chapters.map((c,i)=><button key={i} className={'chapter-item '+(i===chapter?'active':'')} onClick={()=>setChapter(i)}>{i+1}. {c.title||'Untitled'}</button>)}
        <button className="text-button danger" disabled={book.chapters.length===1} onClick={removeChapter}><Trash2 size={15}/> Remove chapter</button>
      </aside>
      <section className="manuscript"><div className="manuscript-top"><span className="eyebrow">CHAPTER {chapter+1}</span><span>{book.chapters[chapter].text.trim()?book.chapters[chapter].text.trim().split(/\s+/).length:0} words</span></div><input className="chapter-title" aria-label="Chapter title" value={book.chapters[chapter].title} onChange={e=>updateChapter('title',e.target.value)} maxLength={160} placeholder="Chapter title"/><textarea className="manuscript-text" aria-label="Chapter manuscript" placeholder="Every story begins with a single word…" value={book.chapters[chapter].text} onChange={e=>updateChapter('text',e.target.value)} maxLength={50000}/></section>
      <aside className="writing-panel"><div className="ai-title"><div className="ai-mark"><Sparkles size={22}/></div><div><h2>Writing Partner</h2><small>Leafmark AI · Groq</small></div></div><p>Ask for a continuation, brainstorm ideas, or polish your prose.</p><div className="quick-actions">{['Continue the story','Proofread this excerpt','Suggest a plot twist','Outline the next chapter'].map(t=><button key={t} onClick={()=>setPrompt(t)}>{t}</button>)}</div>
        <form onSubmit={writing}><label>What would you like help with?<textarea value={prompt} onChange={e=>setPrompt(e.target.value)} maxLength={2000} rows={4} placeholder="Continue the scene with Ayan at the lake…"/></label>{!config.writing_ai&&<small className="muted">Groq API key is not configured. Writing and publishing without AI still work.</small>}<button className="primary wide" type="submit" disabled={!config.writing_ai||!prompt.trim()||aiBusy}>{aiBusy?<Spinner/>:<Sparkles size={17}/>} Generate suggestion</button></form>
        {aiBusy&&<button className="secondary wide" onClick={()=>abort.current?.abort()}>Stop generation</button>}
        {output&&<div className="ai-output"><span className="eyebrow">SUGGESTION — REVIEW BEFORE INSERTING</span><div>{output}</div><button className="secondary wide" disabled={aiBusy} onClick={()=>{const next=book.chapters[chapter].text+'\n\n'+output;if(next.length>50000)return setErr('Suggestion exceeds the chapter limit. Copy and trim it instead.');updateChapter('text',next);setOutput('');notify('Suggestion inserted. Save your draft when ready.')}}><Plus size={17}/> Insert in chapter</button></div>}
        {config.writing_ai&&<small className="muted">Only when you generate a suggestion, the current excerpt and prompt are sent to Groq. Artwork prompts are sent to Cloudflare when requested.</small>}
      </aside>
    </div>
  </div>
}
