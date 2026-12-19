import cairocffi as cairo, math
NAVY=(14/255,26/255,51/255); AMBER=(245/255,165/255,36/255); WHITE=(1,1,1)
def globe(c, cx, cy, r, col=AMBER, lw=None):
    lw = lw or r*0.11
    c.set_source_rgb(*col); c.set_line_width(lw)
    c.arc(cx, cy, r, 0, 2*math.pi); c.stroke()
    c.move_to(cx-r, cy); c.line_to(cx+r, cy); c.stroke()
    for f in (0.42,):
        c.save(); c.translate(cx, cy); c.scale(f, 1); c.arc(0, 0, r, 0, 2*math.pi); c.restore(); c.stroke()
    c.move_to(cx, cy-r); c.line_to(cx, cy+r); c.stroke()
    for dy in (-0.5, 0.5):
        hw = r*math.sqrt(1-dy*dy)
        c.move_to(cx-hw, cy+dy*r); c.line_to(cx+hw, cy+dy*r); c.stroke()
if __name__ == "__main__":
    S=640; s=cairo.ImageSurface(cairo.FORMAT_ARGB32,S,S); c=cairo.Context(s)
    c.set_source_rgb(*NAVY); c.paint()
    globe(c, 320, 255, 120)
    def text(t,size,y,col,sp=0):
        c.select_font_face("Montserrat",0,cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
        w=sum(c.text_extents(ch)[4] for ch in t)+sp*(len(t)-1); x=320-w/2; c.set_source_rgb(*col)
        for ch in t: c.move_to(x,y); c.show_text(ch); x+=c.text_extents(ch)[4]+sp
    text("DUNIYA",86,475,WHITE,4)
    text("DAILY",40,530,AMBER,18)
    s.write_to_png("duniya_dp.png")
