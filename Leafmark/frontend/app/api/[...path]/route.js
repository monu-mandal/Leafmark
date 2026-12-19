export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

async function proxy(request, {params}) {
  const {path} = await params;
  if (!path?.length || path.some(segment => !segment || segment === '.' || segment === '..')) {
    return Response.json({detail:'Invalid endpoint'}, {status:400});
  }
  const base = (process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000').replace(/\/$/,'');
  const url = base + '/api/' + path.map(encodeURIComponent).join('/') + new URL(request.url).search;
  const headers = new Headers();
  for (const key of ['content-type','cookie','x-leafmark','accept']) {
    if (request.headers.has(key)) headers.set(key,request.headers.get(key));
  }
  let body;
  if (!['GET','HEAD'].includes(request.method)) {
    const length = Number(request.headers.get('content-length') || '0');
    if (length > 6 * 1024 * 1024) return Response.json({detail:'Request too large.'},{status:413});
    if (request.body) {
      const reader = request.body.getReader();
      const chunks=[]; let size=0;
      while (true) {
        const {done,value}=await reader.read(); if(done) break;
        size+=value.byteLength;
        if(size>6*1024*1024){await reader.cancel();return Response.json({detail:'Request too large.'},{status:413});}
        chunks.push(value);
      }
      body=Buffer.concat(chunks,size);
    }
  }
  try {
    const upstream = await fetch(url, {method:request.method,headers,body,cache:'no-store',redirect:'manual'});
    const responseHeaders = new Headers();
    for(const key of ['content-type','cache-control','x-content-type-options','referrer-policy','x-accel-buffering']){
      if(upstream.headers.has(key))responseHeaders.set(key,upstream.headers.get(key));
    }
    for(const cookie of upstream.headers.getSetCookie())responseHeaders.append('set-cookie',cookie);
    return new Response(upstream.body,{status:upstream.status,headers:responseHeaders});
  } catch {
    return Response.json({detail:'The Leafmark API is unavailable. Check that the backend has started.'},{status:502});
  }
}
export {proxy as GET,proxy as POST,proxy as PUT,proxy as DELETE,proxy as PATCH,proxy as HEAD};
