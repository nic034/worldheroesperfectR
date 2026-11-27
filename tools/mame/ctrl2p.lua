-- Commandes des deux joueurs en combat à 2 joueurs (DM ou NORMAL) : chaque joueur reçoit-il ses propres entrées ?
-- MODE = dm (défaut) ou normal. O images après le début du combat ($4120 non nul puis 0, $3004 = 2 ; O = 600 par
-- défaut, après l'intro du round) : J1 tient « Left » 120 images, puis J2 « Right » 120 images, puis J1 « Up » 40
-- images, puis J2 « Up » 40 images (une phase toutes les 180 images pour les déplacements, 100 pour les sauts).
-- Sortie : par phase, déplacement x ($2, coordonnée d'écran : bouge aussi quand la caméra défile) et entrées lues par
-- le jeu ($6000 de chaque joueur) ; « CTRL » : OK si chaque joueur ne reçoit que ses propres entrées.
return function(h)
  local dm = (os.getenv("MODE") or "dm") == "dm"
  for k=0,8 do h.start1(500+k*60,8) end
  h.start2(1000,8); h.start2(1060,8)
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  for k=0,6 do h.p2(1120+k*40,"A",8) end
  if dm then h.p1(1700,"Right",8); h.p2(1710,"Right",8) end
  h.p1(1750,"A",8); h.p2(1760,"A",8)
  local J1, J2 = h.J1(), h.J2()
  local start, seen = nil, false
  local O=tonumber(os.getenv("O") or "600")
  local phases = {{O,O+120,J1,"P1 Left","J1 gauche"},{O+180,O+300,J2,"P2 Right","J2 droite"},
                  {O+360,O+400,J1,"P1 Up","J1 haut"},{O+460,O+500,J2,"P2 Up","J2 haut"}}
  local acc = {}
  local res = {}
  for f=1800,5500 do h.at(f,function() local m=h.mem
    local stop=m:read_u8(0x10c120)
    if not start then
      if stop~=0 and m:read_u8(0x10b004)==2 then seen=true end
      if seen and stop==0 then start=f; print(string.format("debut=%d dm=%02x joueurs=%02x stage=%02x",f,m:read_u8(0x105f00),m:read_u8(0x10b408),m:read_u8(0x10b005))) end
      return
    end
    local t=f-start
    for i,p in ipairs(phases) do
      local a,b,J,name,lab=p[1],p[2],p[3],p[4],p[5]
      if t==a then J[name]:set_value(1); h.m.screens[":screen"]:snapshot(string.format("/tmp/ctrl_%s_%d.png",dm and "dm" or "n",i)); acc[i]={x1=m:read_u16(0x100002),x2=m:read_u16(0x100102),y1=m:read_u16(0x100006),y2=m:read_u16(0x100106),i1={},i2={},ymin1=0xffff,ymin2=0xffff} end
      if acc[i] and t>a and t<=b then
        local q=acc[i]
        local e1,e2=m:read_u8(0x106000),m:read_u8(0x106100)
        q.i1[e1]=(q.i1[e1] or 0)+1; q.i2[e2]=(q.i2[e2] or 0)+1
        q.ymin1=math.min(q.ymin1,m:read_u16(0x100006)); q.ymin2=math.min(q.ymin2,m:read_u16(0x100106))
      end
      if t==b then J[name]:set_value(0)
        local q=acc[i]
        local function fmt(t) local s={} for k,v in pairs(t) do s[#s+1]=string.format("%02x:%d",k,v) end table.sort(s) return table.concat(s," ") end
        local dx1=(m:read_u16(0x100002)-q.x1+0x8000)%0x10000-0x8000
        local dx2=(m:read_u16(0x100102)-q.x2+0x8000)%0x10000-0x8000
        print(string.format("PHASE %-9s dx1=%6d dx2=%6d ymin1=%04x(y0 %04x) ymin2=%04x(y0 %04x) entrees1[%s] entrees2[%s]",
          lab,dx1,dx2,q.ymin1,q.y1,q.ymin2,q.y2,fmt(q.i1),fmt(q.i2)))
        res[i]={dx1=dx1,dx2=dx2,j1=q.ymin1<q.y1,j2=q.ymin2<q.y2}
        if i==#phases then
          local function only(t,v) for k,n in pairs(t) do if k~=v and k~=0 then return false end end return (t[v] or 0)>0 end
          local function none(t) for k,_ in pairs(t) do if k~=0 then return false end end return true end
          local ok = only(acc[1].i1,4) and none(acc[1].i2) and only(acc[2].i2,8) and none(acc[2].i1)
                 and only(acc[3].i1,1) and none(acc[3].i2) and only(acc[4].i2,1) and none(acc[4].i1)
          print("CTRL "..(dm and "dm" or "normal").." "..(ok and "OK" or "ECHEC"))
          manager.machine:exit()
        end
      end
    end
  end) end
end
