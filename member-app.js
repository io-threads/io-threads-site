/* Members apps shell (iolin at /iolin/, the loop at /looop.html). The app itself is served by the iolin-app function only to
   paid plans and admins; this script signs the visitor in, asks for the app named by data-member-app on its <script> tag,
   and keeps the copy in IndexedDB so it opens offline for up to grace_days (7) after the last check. Signed out or no
   plan: the saved copy is wiped. Nothing of the apps is in the public pages. */
(function(){
  var me=document.currentScript, APP=(me&&me.getAttribute("data-member-app"))||"iolin", KEY="v:"+APP;
  var DBN="iolin-shell", ST="app";
  function db(){return new Promise(function(res,rej){var r=indexedDB.open(DBN,1);r.onupgradeneeded=function(){r.result.createObjectStore(ST)};
    r.onsuccess=function(){var d=r.result;d.onversionchange=function(){d.close()};res(d)};r.onerror=function(){rej(r.error)}})}
  // every connection closes after its transaction, so a sign-out elsewhere can always delete the database
  function tx(mode,f){return db().then(function(d){return new Promise(function(res,rej){var t=d.transaction(ST,mode),o=f(t.objectStore(ST));
    t.oncomplete=function(){d.close();res(o&&o.result)};t.onerror=function(){d.close();rej(t.error)}})})}
  var load=function(){return tx("readonly",function(s){return s.get(KEY)}).catch(function(){return null})};
  var save=function(v){return tx("readwrite",function(s){return s.put(v,KEY)}).catch(function(){})};
  var wipe=function(){return tx("readwrite",function(s){return s.delete(KEY)}).catch(function(){})};
  function show(s){[].forEach.call(document.querySelectorAll(".is-state"),function(e){e.hidden=e.getAttribute("data-s")!==s})}
  // the member id goes to the app (window globals survive document.open), which keeps one database per member
  function render(html,uid){window.__IOLIN_USER=uid||null;document.open();document.write(html);document.close()}
  // saved copy usable offline: same user, within grace of the server's check, and the device clock hasn't gone backwards
  function fresh(v,uid){var now=Date.now(),age=now-Date.parse(v&&v.checked_at);
    return !!(v&&v.html&&uid&&v.user===uid&&age>=-864e5&&age<(v.grace_days||7)*864e5&&(!v.saved_at||now>=v.saved_at-6e4))}
  // the signed-in user as this browser saved it (offline, getSession() can't refresh an expired token and returns null)
  function storedUid(){var st=[localStorage,sessionStorage];for(var j=0;j<st.length;j++){try{for(var i=0;i<st[j].length;i++){var k=st[j].key(i);
    if(/^sb-.*-auth-token$/.test(k)){var o=JSON.parse(st[j].getItem(k)||"null");if(o&&o.user&&o.user.id)return o.user.id}}}catch(e){}}return null}
  function offline(){return navigator.onLine===false}
  function fromSaved(uid,otherwise){return load().then(function(v){if(fresh(v,uid))render(v.html,uid);else show(otherwise)})}
  function start(){
    show("loading");
    if(!window.iotAuth){var u0=storedUid();if(u0)return fromSaved(u0,"offline");show(offline()?"offline":"error");return}
    iotAuth.session().then(function(sess){
      if(!sess){var u=storedUid();
        if(u&&offline())return fromSaved(u,"offline");      // offline with an expired token: not a sign-out
        wipe();
        if(APP==="looop"){location.replace("/login.html?next=looop.html");return}   // the loop keeps its members-page redirect
        show("signin");return}
      var uid=sess.user&&sess.user.id;
      return load().then(function(saved){
        var have=saved&&saved.user===uid?saved.version:"";
        return fetch(iotAuth.fn+"/iolin-app",{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+sess.access_token},body:JSON.stringify({app:APP,have:have}),cache:"no-store"})
          .then(function(r){
            if(r.status===401){wipe();show("signin");return}
            if(r.status===402){wipe();show("plan");return}
            if(!r.ok)return fromSaved(uid,"error");
            return r.json().then(function(j){if(!j.ok){show("error");return}
              if(j.same&&saved&&saved.html){saved.checked_at=j.checked_at;saved.grace_days=j.grace_days;saved.saved_at=Date.now();return save(saved).then(function(){render(saved.html,uid)})}
              if(!j.html){show("error");return}
              return save({html:j.html,user:j.user,checked_at:j.checked_at,grace_days:j.grace_days,version:j.version,saved_at:Date.now()}).then(function(){render(j.html,uid)});
            });
          },function(){return fromSaved(uid,offline()?"offline":"error")});
      });
    }).catch(function(){var u=storedUid();if(u)return fromSaved(u,"error");show("error")});
  }
  // the offline copy needs the shell and its scripts cached even before the app has run once
  if(APP==="iolin"&&"serviceWorker" in navigator&&(location.protocol==="https:"||location.hostname==="localhost"||location.hostname==="127.0.0.1"))navigator.serviceWorker.register(/\/iolin\/web\/$/.test(location.pathname)?"../sw.js":"sw.js").catch(function(){});
  var b=document.getElementById("is-retry");if(b)b.addEventListener("click",start);
  start();
})();
