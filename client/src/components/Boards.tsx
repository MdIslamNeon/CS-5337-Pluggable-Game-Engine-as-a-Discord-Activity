import { fascistBoard, img } from '../assets';
import type { GameView, Power } from '../types';

// Slot centres measured on the 1683×650 board images.
const BOARD_W = 1683;
const BOARD_H = 650;
const LIBERAL_SLOTS = [389, 617, 845, 1073, 1301];
const FASCIST_SLOTS = [272, 499, 727, 956, 1186, 1415];
const SLOT_Y = 318;
const CARD_W = 180;
const CARD_H = (CARD_W * 240) / 174;
const TRACKER_X = [600, 755, 910, 1065];
const TRACKER_Y = 519;
const TRACKER_SIZE = 62;

// The board images have a dark frame around the coloured board; crop it off
// so the two tracks sit close together. Values are in board-image pixels.
const CROP = { x: 46, y: 44, w: 1600, h: 550 };
const cropOuter: React.CSSProperties = { aspectRatio: `${CROP.w} / ${CROP.h}` };
const cropInner: React.CSSProperties = {
  width: `${(BOARD_W / CROP.w) * 100}%`,
  left: `${(-CROP.x / CROP.w) * 100}%`,
  top: `${(-CROP.y / CROP.h) * 100}%`,
};

function slotStyle(x: number): React.CSSProperties {
  return {
    left: `${((x - CARD_W / 2) / BOARD_W) * 100}%`,
    top: `${((SLOT_Y - CARD_H / 2) / BOARD_H) * 100}%`,
    width: `${(CARD_W / BOARD_W) * 100}%`,
  };
}

export const POWER_TEXT: Record<Power, string> = {
  investigate: 'Investigate loyalty',
  special_election: 'Special election',
  peek: 'Policy peek',
  execute: 'Execution',
};

export default function Boards({ game }: { game: GameView }) {
  const tracker = Math.min(game.electionTracker, 3);
  return (
    <div className="boards">
      <div className="board" style={cropOuter}>
        <div className="board-inner" style={cropInner}>
          <img src={img.boardLiberal} alt="Liberal track" />
          {LIBERAL_SLOTS.slice(0, game.liberalPolicies).map((x, i) => (
            <img key={i} className="board-card" style={slotStyle(x)} src={img.boardPolicyLiberal} alt="Liberal policy" />
          ))}
          <img
            className="board-tracker"
            src={img.boardTracker}
            alt={`Failed elections ${game.electionTracker}`}
            style={{
              left: `${((TRACKER_X[tracker] - TRACKER_SIZE / 2) / BOARD_W) * 100}%`,
              top: `${((TRACKER_Y - TRACKER_SIZE / 2) / BOARD_H) * 100}%`,
              width: `${(TRACKER_SIZE / BOARD_W) * 100}%`,
            }}
          />
        </div>
      </div>
      <div className="board" style={cropOuter}>
        <div className="board-inner" style={cropInner}>
          <img src={fascistBoard[game.track]} alt="Fascist track" />
          {FASCIST_SLOTS.slice(0, game.fascistPolicies).map((x, i) => (
            <img key={i} className="board-card" style={slotStyle(x)} src={img.boardPolicyFascist} alt="Fascist policy" />
          ))}
        </div>
      </div>
    </div>
  );
}

/** Deck / discard counts and election tracker, shown next to the local player's seat. */
export function BoardInfo({ game }: { game: GameView }) {
  return (
    <div className="board-info">
      <div className="pile" title="Draw pile">
        <img src={img.boardDraw} alt="Draw pile" />
        <span>Draw {game.deckCount}</span>
      </div>
      <div className="pile" title="Discard pile">
        <img src={img.boardDiscard} alt="Discard pile" />
        <span>Discard {game.discardCount}</span>
      </div>
      <div className="pile-tracker">Election tracker {game.electionTracker}/3</div>
      {game.vetoUnlocked && <div className="tag">Veto unlocked</div>}
      {game.pendingPower && <div className="tag">Power: {POWER_TEXT[game.pendingPower]}</div>}
    </div>
  );
}
