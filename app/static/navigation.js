(() => {
  'use strict';
  const select=document.querySelector('#navigation-rack');
  if(!select) return;
  const start=document.querySelector('#navigation-start');
  const stop=document.querySelector('#navigation-stop');
  const center=document.querySelector('#navigation-center');
  const mode=document.querySelector('#navigation-mode');
  const link=document.querySelector('#navigation-directions');
  const status=document.querySelector('#navigation-status');
  const summary=document.querySelector('#navigation-summary');
  let racks=[],destination=null,position=null,accuracy=null,updatedAt=null;
  let active=false,watchId=null,generation=0,deadline=null;
  const engine=window.CicloRecommendations;
  function clearDeadline(){if(deadline!==null)window.clearTimeout(deadline);deadline=null;}
  function render(){
    start.disabled=active;stop.disabled=!active;center.disabled=!position;
    link.hidden=!destination;
    if(destination){
      const point=destination.coordinates;
      // Google Maps obtains its own origin. Never embed the student's GPS in this URL.
      link.href=`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(`${point.latitude},${point.longitude}`)}&travelmode=${mode.value==='bicycling'?'bicycling':'walking'}&dir_action=navigate`;
      const distance=position ? Math.round(engine.distanceMeters(position,point)) : null;
      summary.textContent=distance===null ? `Destination: ${destination.name}. Start GPS to see your position and distance.` : `${destination.name} · ${distance} m away in a straight line. Follow mapped paths in Google Maps for directions.`;
    } else {
      link.removeAttribute('href');
      summary.textContent='Choose a destination rack to get directions.';
    }
  }
  function setDestination(id){
    destination=racks.find(rack=>rack.id===id)||null;select.value=destination?.id || '';
    window.CicloCampusMap?.showDestination(destination?.coordinates || null);
    render();
  }
  function clearPosition(){
    position=null;accuracy=null;updatedAt=null;
    window.CicloCampusMap?.clearPosition();render();
  }
  function stopGps(){
    ++generation;active=false;clearDeadline();
    if(watchId!==null){navigator.geolocation?.clearWatch(watchId);watchId=null;}
    render();
  }
  function fail(code){
    stopGps();clearPosition();
    status.textContent=code===1 ? 'GPS permission was denied. Allow location for this site in your browser. Google Maps directions are still available.' : 'GPS could not get your position. Check device Location services or try Edge or Chrome. Google Maps directions are still available.';
  }
  function showPosition(point,precision,timestamp){
    if(!engine.validPosition(point))return;
    position={latitude:point.latitude,longitude:point.longitude};
    accuracy=Number.isFinite(precision)&&precision>=0 ? precision : null;
    updatedAt=timestamp;
    window.CicloCampusMap?.setPosition(position,accuracy);
    render();
  }
  start.addEventListener('click',()=>{
    if(active)return;
    if(!navigator.geolocation || window.isSecureContext===false){fail(2);return;}
    active=true;const token=++generation;let first=true;render();
    status.textContent='Starting GPS… Allow location access if asked. Keep this page visible while navigating.';
    deadline=window.setTimeout(()=>{if(token===generation)fail(3);},35000);
    try{
      const id=navigator.geolocation.watchPosition(result=>{
        if(token!==generation || !active)return;
        if(!engine.validPosition(result.coords)){fail(2);return;}
        const timestamp=Number.isFinite(result.timestamp)?result.timestamp:Date.now();
        if(Date.now()-timestamp>60000 || timestamp>Date.now()+1000)return;
        clearDeadline();showPosition(result.coords,result.coords.accuracy,timestamp);
        if(first){window.CicloCampusMap?.centerPosition();first=false;}
        status.textContent=accuracy===null ? 'GPS is active while this page is visible. Stop GPS when you finish.' : `GPS is active · approximate accuracy ±${Math.round(accuracy)} m. Nearby racks may be hard to distinguish.`;
      },error=>{if(token===generation && active)fail(error.code);},{enableHighAccuracy:true,timeout:20000,maximumAge:10000});
      if(token===generation && active)watchId=id;
      else navigator.geolocation.clearWatch(id);
    }catch(error){fail(error.name==='SecurityError'?1:2);}
  });
  stop.addEventListener('click',()=>{stopGps();clearPosition();status.textContent='GPS stopped. You can still open directions to your selected rack.';});
  center.addEventListener('click',()=>window.CicloCampusMap?.centerPosition());
  select.addEventListener('change',()=>setDestination(select.value));
  mode.addEventListener('change',render);
  document.addEventListener('ciclorum:rack-changed',event=>setDestination(event.detail?.rackId));
  document.addEventListener('ciclorum:navigate-rack',event=>{
    setDestination(event.detail?.rackId);
    document.querySelector('#navigation-title').focus({preventScroll:true});
    document.querySelector('#navigation-title').scrollIntoView({behavior:'auto',block:'start'});
  });
  function pause(){if(active){stopGps();clearPosition();status.textContent='GPS paused because you left this page. Press Start GPS to resume.';}}
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pause();});
  window.addEventListener('pagehide',pause);
  window.setInterval(()=>{
    if(position && Date.now()-updatedAt>60000){clearPosition();status.textContent='Your map position expired. Stop and restart GPS to update it.';}
  },15000);
  document.addEventListener('ciclorum:languagechange',render);
  async function load(){
    try{
      const response=await fetch('/api/locations');if(!response.ok)throw Error('Unavailable');
      racks=(await response.json()).filter(rack=>engine.rackPosition(rack));
      for(const rack of racks){const option=document.createElement('option');option.value=rack.id;option.textContent=rack.name;select.append(option);}
      select.disabled=!racks.length;
      setDestination(document.querySelector('#location-select').value);
    }catch(error){summary.textContent='Navigation destinations could not be loaded. Refresh the page to try again.';}
  }
  render();load();
})();
