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
      <div className="board">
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
      <div className="board">
        <img src={fascistBoard[game.track]} alt="Fascist track" />
        {FASCIST_SLOTS.slice(0, game.fascistPolicies).map((x, i) => (
          <img key={i} className="board-card" style={slotStyle(x)} src={img.boardPolicyFascist} alt="Fascist policy" />
        ))}
      </div>
      <div className="piles">
        <div className="pile">
          <img src={img.boardDraw} alt="" />
          <span>Draw pile {game.deckCount}</span>
        </div>
        <div className="pile">
          <img src={img.boardDiscard} alt="" />
          <span>Discard pile {game.discardCount}</span>
        </div>
        <div className="pile-info">
          <div>Election tracker: {game.electionTracker}/3</div>
          {game.vetoUnlocked && <div className="tag">Veto unlocked</div>}
          {game.pendingPower && <div className="tag">Presidential power: {POWER_TEXT[game.pendingPower]}</div>}
        </div>
      </div>
    </div>
  );
}
