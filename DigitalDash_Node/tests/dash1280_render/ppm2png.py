import sys,zlib,struct
for p in sys.argv[1:]:
    f=open(p,'rb'); f.readline(); w,h=map(int,f.readline().split()); f.readline(); d=f.read()
    c=lambda t,b:struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b))
    raw=b''.join(b'\0'+d[y*w*3:(y+1)*w*3] for y in range(h))
    open(p[:-4]+'.png','wb').write(b'\x89PNG\r\n\x1a\n'+c(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+c(b'IDAT',zlib.compress(raw,9))+c(b'IEND',b''))
