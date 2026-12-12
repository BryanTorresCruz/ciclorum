(() => {
  'use strict';
  const container = document.querySelector('#campus-map');
  const status = document.querySelector('#campus-map-status');
  const fitButton = document.querySelector('#map-fit-campus');
  if (!container) return;
  if (!window.L) {
    status.textContent = 'Map unavailable. Check your internet connection or use the location dropdown below.';
    return;
  }
  const L = window.L;
  const map = L.map(container, {scrollWheelZoom:false}).setView([18.2125,-67.1412],16);
  const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom:19,
    attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(map);
  let userDot=null,accuracyCircle=null,targetRing=null,userPosition=null;
  window.CicloCampusMap={
    setPosition(point,accuracy){
      this.clearPosition();userPosition=[point.latitude,point.longitude];
      if(accuracy!==null)accuracyCircle=L.circle(userPosition,{radius:accuracy,color:'#2563eb',weight:1,fillOpacity:0.08,interactive:false}).addTo(map);
      userDot=L.circleMarker(userPosition,{radius:8,color:'#fff',weight:3,fillColor:'#2563eb',fillOpacity:1,interactive:false}).addTo(map);
    },
    clearPosition(){
      if(userDot)map.removeLayer(userDot);if(accuracyCircle)map.removeLayer(accuracyCircle);
      userDot=null;accuracyCircle=null;userPosition=null;
    },
    centerPosition(){if(userPosition)map.setView(userPosition,18);},
    showDestination(point){
      if(targetRing)map.removeLayer(targetRing);targetRing=null;
      if(point){const target=[point.latitude,point.longitude];targetRing=L.circleMarker(target,{radius:22,color:'#c65c14',weight:4,fillOpacity:0,interactive:false}).addTo(map);map.setView(target,18);}
    }
  };
  tiles.on('tileerror', () => {
    status.textContent = 'Map background unavailable. Rack pins still work; you can also use the location dropdown below.';
  });
  const bounds = [];
  fitButton.addEventListener('click', () => {
    if (bounds.length) map.fitBounds(bounds,{padding:[32,32],maxZoom:17});
  });
  async function load() {
    try {
      const response = await fetch('/api/locations');
      if (!response.ok) throw new Error('Locations unavailable');
      const racks = await response.json();
      const groups = new Map();
      for (const rack of racks) {
        const point = window.CicloRecommendations.rackPosition(rack);
        if (!point) continue;
        const key = `${point.latitude},${point.longitude}`;
        if (!groups.has(key)) groups.set(key,{point,racks:[]});
        groups.get(key).racks.push(rack);
      }
      for (const {point,racks:group} of groups.values()) {
        const position = [point.latitude,point.longitude];
        bounds.push(position);
        const popup = document.createElement('div');
        const heading = document.createElement('strong');
        heading.textContent = group[0].section || group[0].area;
        heading.setAttribute('translate','no');
        const list = document.createElement('ul');
        list.className = 'campus-map-racks';
        for (const rack of group) {
          const item = document.createElement('li');
          const name = document.createElement('strong');
          name.textContent = rack.name;
          name.setAttribute('translate','no');
          const capacity = document.createElement('p');
          const low = rack.capacity_min ?? rack.capacity;
          const high = rack.capacity_max ?? rack.capacity;
          capacity.textContent = `${low === high ? low : `${low}–${high}`} spaces · ${rack.capacity_status === 'confirmed' ? 'confirmed capacity' : 'estimated capacity — pending measurement'}`;
          const button = document.createElement('button');
          button.type = 'button';
          button.textContent = 'View this rack';
          button.addEventListener('click', () => {
            document.dispatchEvent(new CustomEvent('ciclorum:select-rack',{detail:{rackId:rack.id}}));
            map.closePopup();
          });
          const navigate=document.createElement('button');
          navigate.type='button';navigate.textContent='Directions to this rack';
          navigate.addEventListener('click',()=>{
            document.dispatchEvent(new CustomEvent('ciclorum:navigate-rack',{detail:{rackId:rack.id}}));map.closePopup();
          });
          item.append(name,capacity,button,navigate);
          list.append(item);
        }
        popup.append(heading,list);
        const label = group.map(rack=>rack.name).join('; ');
        L.marker(position,{
          title:label,alt:label,keyboard:true,
          icon:L.divIcon({className:'campus-rack-pin',html:`<span>${group.length}</span>`,iconSize:[40,40],iconAnchor:[20,38],popupAnchor:[0,-32]})
        }).addTo(map).bindPopup(popup,{maxWidth:310});
      }
      fitButton.disabled = !bounds.length;
      if (bounds.length) map.fitBounds(bounds,{padding:[32,32],maxZoom:17});
      status.textContent = bounds.length ? 'Select a pin to view its racks. Numbers show how many racks share that pin.' : 'No confirmed rack pins yet. Use the location dropdown below.';
    } catch (error) {
      status.textContent = 'Rack pins could not be loaded. Refresh the page or use the location dropdown below.';
    }
  }
  load();
})();
