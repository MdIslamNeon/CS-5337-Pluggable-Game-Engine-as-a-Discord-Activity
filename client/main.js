import { DiscordSDK } from '@discord/embedded-app-sdk';
import './style.css';
import cover from './assets/cover.png';

const clientId = import.meta.env.VITE_DISCORD_CLIENT_ID;

// Discord adds frame_id to the URL when it loads the Activity.
// In a normal browser tab it's missing, so we skip Discord sign-in there.
const inDiscord = new URLSearchParams(window.location.search).has('frame_id');

function renderCover() {
  const card = document.createElement('div');
  card.className = 'title-card';

  const img = document.createElement('img');
  img.src = cover;
  img.alt = 'Secret Hitler';
  img.className = 'cover';

  const btn = document.createElement('button');
  btn.className = 'start-btn';
  btn.textContent = 'Connecting…';
  btn.disabled = true;

  card.append(img, btn);
  document.querySelector('#app').replaceChildren(card);
  return btn;
}

async function setupDiscordSdk() {
  const discordSdk = new DiscordSDK(clientId);
  await discordSdk.ready();

  const { code } = await discordSdk.commands.authorize({
    client_id: clientId,
    response_type: 'code',
    state: '',
    prompt: 'none',
    scope: ['identify', 'guilds'],
  });

  const response = await fetch('/api/token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code }),
  });
  const { access_token } = await response.json();

  const auth = await discordSdk.commands.authenticate({ access_token });
  if (!auth) throw new Error('Authenticate command failed');

  // Keep what the next step (socket + lobby) will need.
  return { auth, accessToken: access_token, roomId: discordSdk.instanceId };
}

const startBtn = renderCover();
let session = null;

startBtn.addEventListener('click', () => {
  // Next step: open the socket, join the room, show the lobby.
  console.log('Start clicked', session);
});

function ready() {
  startBtn.textContent = 'Start';
  startBtn.disabled = false;
}

if (inDiscord) {
  setupDiscordSdk()
      .then((s) => { session = s; ready(); })
      .catch((err) => {
        console.error(err);
        startBtn.textContent = 'Sign-in failed';
      });
} else {
  ready(); // plain browser tab (local testing only)
}