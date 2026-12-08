(() => {
  const panel=document.querySelector('#rack-finder');
  if(!panel) return;
  const status=document.querySelector('#finder-status');
  const gpsStatus=document.querySelector('#finder-location-status');
  const locate=document.querySelector('#finder-locate');
  const forget=document.querySelector('#finder-forget');
  const refresh=document.querySelector('#finder-refresh');
  let position=null, locatedAt=null, racks=[], reports=[], fetchVersion=0, gpsVersion=0;
  let dataReady=false, gpsPending=false;
  function showCard(id, item, empty) {
    const card=document.querySelector(id);
    card.replaceChildren();
    const message=document.createElement('p');
    if(!item) { message.textContent=empty;card.append(message);return; }
    const name=document.createElement('h4');name.textContent=item.rack.name;card.append(name);
    const area=document.createElement('p');area.textContent=item.rack.section || item.rack.area;card.append(area);
    message.textContent=item.distance===null ? 'Distance unavailable: confirmed rack coordinates are needed.' : `${Math.round(item.distance)} m away in a straight line (not a walking route).`;
    card.append(message);
    const availability=document.createElement('p');
    availability.textContent=item.fresh ? `${item.free} spaces reported free · ${new Date(item.report.reported_at).toLocaleString(window.CicloI18n?.locale || [], {dateStyle:'medium',timeStyle:'short'})}. Rider report; availability may change.` : 'No fresh availability report. Free spaces are unknown.';
    card.append(availability);
    const button=document.createElement('button');button.type='button';button.className='history-refresh';button.textContent='View this rack';
    button.addEventListener('click',()=>document.dispatchEvent(new CustomEvent('ciclorum:select-rack',{detail:{rackId:item.rack.id}})));
    card.append(button);
  }
  function render() {
    const activePosition=locatedAt && Date.now()-locatedAt<=300000 ? position : null;
    if(position && !activePosition) gpsStatus.textContent='Your location is more than five minutes old. Use my location again to update distances.';
    const ranking=window.CicloRecommendations.rankRacks(dataReady ? racks : [],dataReady ? reports : [],activePosition);
    locate.disabled=!dataReady || !ranking.locatedRacks || gpsPending;
    forget.disabled=!position && !gpsPending;
    document.querySelector('#finder-coordinate-status').textContent=`${ranking.locatedRacks} of ${ranking.totalRacks} racks have confirmed GPS positions. ${ranking.locatedRacks < ranking.totalRacks ? 'Nearest-rack results cover only mapped racks. Unmapped racks may be closer.' : ''}`;
    showCard('#finder-nearest',ranking.nearest,!ranking.locatedRacks ? 'Nearest-rack suggestions are waiting for confirmed rack map pins. No distances are guessed.' : 'Press Use my location to find the nearest mapped rack.');
    showCard('#finder-most-space',ranking.mostSpace,'No fresh reports of free spaces are available. Share a new report or refresh later.');
  }
  async function load() {
    const version=++fetchVersion;
    refresh.disabled=true;
    status.textContent='Checking the latest rack reports…';
    try {
      const [locationsResponse,reportsResponse]=await Promise.all([fetch('/api/locations',{cache:'no-store'}),fetch('/api/reports',{cache:'no-store'})]);
      if(!locationsResponse.ok || !reportsResponse.ok) throw new Error('Unavailable');
      const [newRacks,newReports]=await Promise.all([locationsResponse.json(),reportsResponse.json()]);
      if(version!==fetchVersion) return;
      racks=newRacks;reports=newReports;dataReady=true;render();
      status.textContent='Suggestions updated. Most free space uses fresh rider counts, not total rack size. Ties use distance when known.';
    } catch(error) {
      if(version!==fetchVersion) return;
      dataReady=false;locate.disabled=true;
      document.querySelector('#finder-nearest').replaceChildren();document.querySelector('#finder-most-space').replaceChildren();
      racks=[];reports=[];
      status.textContent='Suggestions could not be refreshed. Try Refresh suggestions again; the rack directory is still available.';
    } finally {if(version===fetchVersion) refresh.disabled=false;}
  }
  locate.addEventListener('click',()=>{
    if(locate.disabled) return;
    if(!navigator.geolocation) {gpsStatus.textContent='Location is unavailable in this browser. You can still compare recent free-space reports.';return;}
    const version=++gpsVersion;
    gpsPending=true;
    locate.disabled=true;forget.disabled=false;
    gpsStatus.textContent='Waiting for your browser’s location permission…';
    navigator.geolocation.getCurrentPosition(result=>{
      if(version!==gpsVersion) return;
      gpsPending=false;
      if(!window.CicloRecommendations.validPosition(result.coords)) {render();gpsStatus.textContent='The device returned an invalid location. Please try again.';return;}
      position={latitude:result.coords.latitude,longitude:result.coords.longitude};locatedAt=Date.now();
      const accuracy=Number.isFinite(result.coords.accuracy) ? Math.round(result.coords.accuracy) : null;
      gpsStatus.textContent=`Location used only in this browser.${accuracy!==null ? ` Approximate accuracy: ±${accuracy} m; nearby racks may be hard to distinguish.` : ''}`;
      render();load();
    },error=>{
      if(version!==gpsVersion) return;
      gpsPending=false;position=null;locatedAt=null;render();
      gpsStatus.textContent=error.code===1 ? 'Location permission was denied. You can still compare recent free-space reports.' : error.code===3 ? 'Location timed out. Try again or choose a rack manually.' : 'Your location could not be found. Choose a rack manually or try again.';
    },{enableHighAccuracy:true,timeout:15000,maximumAge:60000});
  });
  forget.addEventListener('click',()=>{
    ++gpsVersion;gpsPending=false;position=null;locatedAt=null;render();gpsStatus.textContent='Location cleared. You can keep comparing recent free-space reports without sharing your position.';
  });
  refresh.addEventListener('click',load);
  window.setInterval(()=>{if(!document.hidden) load();},60000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden) load();});
  document.addEventListener('ciclorum:languagechange',render);
  load();
})();
