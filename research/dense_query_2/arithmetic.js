// Standalone arithmetic check. JS BigInt, no inference, RNG or external calls.
function audit() {
  function need(x, msg){ if(!x) throw Error(msg) }
  const states=[0,1,2,3], u=[1n,1n,-1n,-1n], w=[1n,-1n,1n,-1n]
  const z=states.map(i=>u[i]*w[i]), ones=states.map(()=>1n)
  const K=states.map(i=>states.map(j=>32n+6n*u[i]*u[j]+w[i]*w[j]+2n*z[i]*z[j]))
  const sum=x=>x.reduce((a,b)=>a+b,0n)
  function det(matrix) {
    if(!matrix.length)return 1n
    return sum(matrix[0].map((a,j)=>(j%2?-1n:1n)*a*det(matrix.slice(1).map(row=>row.filter((_,k)=>k!==j)))))
  }
  need(K[0].join()==='41,35,25,27' && det(K)*32n===3n*32n**4n,'determinant')
  for(const [s,v] of [[128n,ones],[24n,u],[8n,z],[4n,w]])
    for(const i of states)need(sum(states.map(j=>K[i][j]*v[j]))===s*v[i],'Walsh')
  let max=false
  for(const a of states)for(const b of states)for(const i of states)for(const j of states){
    const d=41n**2n*K[a][j]*K[b][i]-25n**2n*K[a][i]*K[b][j]
    need(d>=0n,'cross ratio')
    max ||= d===0n
  }
  need(max,'attained contrast')
  const exp=[]
  for(const [denom,k] of [[8n,1n],[32n,2n],[48n,1n]]){
    const d=1000000n*denom
    function least(x,y){
      for(let j=1n;j<=256n;j++) if(x*100000n**j<=y*271828n**j) return j
      throw Error('risk')
    }
    const burn=least(8n*d,1n), ell=least(128n*k*16n*d,15n)
    need(burn===(denom===8n?18n:20n) && ell===(denom===8n?21n:23n),'exponents')
    exp.push({field_denominator:Number(d),k:Number(k),burn:Number(burn),ell:Number(ell)})
  }
  const raw={}
  for(const tag of ['minus','plus','ratio','direction','dropped']){
    const special=tag==='direction'||tag==='dropped'
    const joint=()=>states.map(()=>states.map(()=>0n))
    const X=joint(), Y=joint()
    let worlds=0
    for(let t=0;t<4096;t++){
      const a=t&3,x=(t>>2)&3,y=(t>>4)&3,b=(t>>6)&3
      const adjustedK=K[a][b]-(tag==='dropped'?2n*z[a]*z[b]:0n)
      const by=16n+3n*u[a]*u[y]
      const bx=special?(64n+15n*z[a]*u[x])*[13n,1n,7n,7n][x]:16n+3n*w[a]*u[x]
      const prior=special?8n+7n*z[b]:4n+(tag==='minus'?-3n:3n)*u[b]
      const scale=(tag==='ratio'&&u[b]<0n)?8n:1n
      const weight=adjustedK*by*bx*prior*scale
      X[b][x]+=weight
      Y[b][y]+=weight
      worlds++
    }
    const perB=X.map(sum), Z=sum(perB)
    const marginal=m=>states.map(i=>sum(states.map(j=>m[j][i])))
    need(worlds===4096 && Z===sum(Y.map(sum)),'worlds')
    if(!special){
      for(const b of states)for(const q of states){
        need(2048n*X[b][q]===(512n+3n*w[b]*u[q])*perB[b],'X response')
        need(1024n*Y[b][q]===(256n+9n*u[b]*u[q])*perB[b],'Y response')
      }
      need(marginal(X).every(v=>4n*v===Z),'uniform X')
    }
    raw[tag]={worlds,X:marginal(X),Y:marginal(Y),perB,Z}
  }
  const {minus,plus,ratio,direction,dropped}=raw
  const diff=(a,b,label,i,p,q)=>{const r=a[label][i]*b.Z-b[label][i]*a.Z;need(q*(r<0n?-r:r)===p*a.Z*b.Z,'difference '+label)}
  for(const i of states){
    diff(plus,minus,'Y',i,27n,2048n)
    diff(ratio,plus,'Y',i,147n,20480n)
  }
  need(sum(plus.perB.slice(2))*8n===plus.Z && sum(ratio.perB.slice(2))*15n===8n*ratio.Z,'normalizers')
  need(direction.X[0]*28n*8192n===13n*(8192n+105n)*direction.Z && dropped.X[0]*28n===13n*dropped.Z,'direction')
  diff(direction,dropped,'X',0,195n,32768n)
  const rates=[[32,2],[32,1],[96,1],[64,1],[128,1]].map(([n,k])=>36*n*n+16*k*n)
  need((rates[0]+3*rates[1])*32768===4915724288 && rates[2]*2048===682622976,'work')
  return JSON.parse(JSON.stringify({K_times_32:K,det_times_32:3,max_odds:'1681/625',exp,rates,raw,unit:'unnormalized integer weights within each fixture; arbitrary positive scales cancel'},(_,v)=>typeof v==='bigint'?String(v):v))
}

console.log(JSON.stringify(audit(), null, 2))
