const sharp=require('sharp'),fs=require('fs')
sharp(__dirname+'/stone.webp').removeAlpha().raw().toBuffer().then(data=>{
 if(data.length!==768*768*3)throw Error('Expected a 768 square RGB material')
 fs.writeFileSync('raw/stone.raw',data)
})
