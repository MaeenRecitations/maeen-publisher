"""Meaning alignment: for every translation word, which recited Arabic word it carries. Sources: word-by-word glosses (en, ur, id) and full translations (quran.com), all 6236 verses.
ibm(lang) trains p(translation word | Arabic word); post(...) gives for a verse a matrix [translation word][Arabic word]."""
import json,re,math,collections,difflib,pickle,os,sys
D=os.path.dirname(os.path.abspath(__file__)); TID={'en':20,'ur':54,'id':134}
ZW=dict.fromkeys(map(ord,'\u200c\u200d\u200e\u200f\ufeff'))
AR=re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]')
def ar(w):
    w=AR.sub('',w); w=re.sub('[ٱأإآ]','ا',w).replace('ى','ي').replace('ة','ه')
    for p in('وال','فال','بال','كال','لل','ال'):
        if w.startswith(p) and len(w)-len(p)>=3: return w[len(p):]
    if w[:1] in 'وف' and len(w)>=4: w=w[1:]
    return w
def norm(w,l):
    w=re.sub(r'^[\W_]+|[\W_]+$','',w.translate(ZW)).lower(); w=w.replace('’',"'")
    if l=='en':
        w=w.translate(str.maketrans('āīūḥḍṣṭẓʿʾ','aiuhdstz  ')).replace(' ','')
        for s in("'s",'ing','ed','es','s','ly','e'):
            if w.endswith(s) and len(w)-len(s)>=3: w=w[:-len(s)]; break
        if len(w)>4 and w[-1]=='i': w=w[:-1]+'y'
    if l=='id':
        w=w.replace('-nya','').replace('-mu','').replace('-ku','').replace('-','')
        for s in('nya','lah','kah','kan','mu','ku','an','i'):
            if w.endswith(s) and len(w)-len(s)>=4: w=w[:-len(s)]; break
        for p in('memper','meng','meny','mem','men','me','ber','di','ter','peng','pen','pem','ke','se'):
            if w.startswith(p) and len(w)-len(p)>=4: w=w[len(p):]; break
    if l=='ur': w=w.replace('ة','ہ').replace('ه','ہ').replace('ي','ی').replace('ك','ک').replace('أ','ا')
    return w
def corpus(l):
    G=[];A=[]
    for c in range(1,115):
        for v in json.load(open(f'{D}/g_{c:03d}_{l}.json',encoding='utf-8')): A.append([ar(w[0]) for w in v]); G.append([[x for x in (norm(y,l) for y in re.split(r'[\s\-۔/]+',w[1])) if x] for w in v])
    T=[re.sub(r'<sup.*?</sup>|<[^>]+>','',x['text']).split() for x in json.load(open(f'{D}/t_{TID[l]}.json',encoding='utf-8'))['translations']]
    return A,G,[[norm(w,l) for w in t] for t in T]
def ibm(l):
    f=f'{D}/ibm_{l}.pkl'
    if os.path.exists(f): return pickle.load(open(f,'rb'))
    A,G,T=corpus(l); df=collections.Counter(x for t in T for x in set(t)); N=len(T)
    p=collections.defaultdict(lambda:collections.defaultdict(float))
    for a,g in zip(A,G):
        for w,xs in zip(a,g):
            for x in xs: p[w][x]+=1/len(xs)
    for it in range(6):
        c=collections.defaultdict(lambda:collections.defaultdict(float))
        for a,g,t in zip(A,G,T):
            for w,xs in zip(a,g):
                for x in xs: c[w][x]+=0.7/len(xs)
            n=len(a);m=len(t)
            for i,x in enumerate(t):
                if not x: continue
                q=[((p[w][x] if x in p[w] else 0) + (1e-4 if it<4 else 1e-6))*math.exp(-abs(i/m-j/n)*4) for j,w in enumerate(a)]
                s=sum(q)+2e-4
                for w,z in zip(a,q):
                    if z/s>1e-3: c[w][x]+=z/s
        p=collections.defaultdict(dict)
        for w,d in c.items():
            s=sum(d.values()); p[w]={x:z/s for x,z in d.items() if z/s>1e-4}
        p=collections.defaultdict(dict,p)
    r=({w:d for w,d in p.items()},{x:math.log(N/d) for x,d in df.items()})
    pickle.dump(r,open(f,'wb')); return r
_M={}
def model(l):
    if l not in _M: _M[l]=ibm(l)
    return _M[l]
def gl(c,a,l):
    k=(c,l)
    if k not in _M: _M[k]=json.load(open(f'{D}/g_{c:03d}_{l}.json',encoding='utf-8'))
    return _M[k][a-1]
def lex(x,y):
    if x==y: return 1.0
    if min(len(x),len(y))<4: return 0
    k=0
    for u,v in zip(x,y):
        if u!=v: break
        k+=1
    return 0.8 if k>=max(4,0.7*max(len(x),len(y))) else 0
def post(c,a,l,W):
    """W: translation words of the verse -> P[i][j], weight[i] (how sure and how telling the word is)"""
    p,idf=model(l); g=gl(c,a,l); A=[ar(w[0]) for w in g]; G=[[y for y in (norm(z,l) for z in re.split(r'[\s\-۔/]+',w[1])) if y] for w in g]; n=len(A);m=len(W);P=[];w8=[]
    br=0
    for i,w in enumerate(W):
        if '[' in w or '(' in w: br=1
        x=norm(w,l); q=[]
        for j in range(n):
            s=p.get(A[j],{}).get(x,0)+(0.6*max((lex(x,y) for y in G[j]),default=0) if x else 0); q.append(s*math.exp(-abs((i+.5)/m-(j+.5)/n)*3.0))
        t=sum(q); best=max(q) if q else 0
        P.append([z/t for z in q] if t>0 else [0]*n)
        inf=min(1,max(0,(idf.get(x,6)-1.2)/3.0)); w8.append(0 if t<=0 or best<0.01 else inf*min(1,best/0.15)*(0.35 if br else 1))
        if ']' in w or ')' in w: br=0
    return P,w8
def mis(P,w8,b):
    """misplaced weight for a cut before translation word p, when the card ends after Arabic word b (1-based)"""
    L=[w*sum(q[b:]) for q,w in zip(P,w8)]; R=[w*sum(q[:b]) for q,w in zip(P,w8)]; m=len(P); out=[0]*(m+1); s=sum(R)
    for p in range(m+1):
        out[p]=s
        if p<m: s+=L[p]-R[p]
    return out
