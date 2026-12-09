// Tombol "Pesan" dibungkus <a>. Firefox tidak mengikuti tautan <a> bila yang diklik adalah <button> di dalamnya,
// jadi navigasinya dilakukan lewat onClick supaya perilakunya sama di semua peramban.
export const bukaPesan = (e) => {
  e.preventDefault();
  window.location.assign("/pesan");
};
