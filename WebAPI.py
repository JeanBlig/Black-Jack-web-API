from flask import Flask, render_template, jsonify, request, session
from blackjack import Deck, Hand, Chips, Card

app = Flask(__name__)
app.secret_key = "supersecretkey"  # required for session storage


def serialize_deck(deck):
    return [(c.suit, c.rank) for c in deck.deck]


def deserialize_deck(deck_data):
    return [Card(suit, rank) for suit, rank in deck_data]


# --- Helpers must be defined BEFORE routes are used ---
def is_blackjack(hand):
    return len(hand.cards) == 2 and hand.value == 21


def resolve_game(player_hand, dealer_hand, chips):
    """
    Mutates chips based on outcome. Returns a result string.
    """
    result = ""
    # Player busts
    if player_hand.value > 21:
        chips.lose_bet()
        result = "Player busts! Dealer wins."
    # Dealer busts
    elif dealer_hand.value > 21:
        chips.win_bet()
        result = "Dealer busts! Player wins."
    # Player natural blackjack (2-card 21) pays 3:2
    elif is_blackjack(player_hand) and not is_blackjack(dealer_hand):
        # pay 1.5x bet (blackjack)
        payout = int(1.5 * chips.bet)
        chips.total += payout
        result = f"Blackjack! Player wins 3:2 (won {payout})."
    # If both have blackjack treat as push
    elif is_blackjack(player_hand) and is_blackjack(dealer_hand):
        result = "Push — both have Blackjack!"
    elif player_hand.value > dealer_hand.value:
        chips.win_bet()
        result = "Player wins!"
    elif dealer_hand.value > player_hand.value:
        chips.lose_bet()
        result = "Dealer wins!"
    else:
        result = "Push. It's a tie!"

    return result
# -----------------------------------------------------


@app.route('/')
def index():
    return render_template('index.html', dealer=[], player=[])

@app.route('/start', methods=['POST'])
def start_game():
    session['in_progress'] = True
    deck = Deck()
    player_hand = Hand()
    dealer_hand = Hand()

    # Get bet from request JSON
    data = request.get_json() or {}
    bet_amount = int(data.get("bet", 0))

    # Always ensure chips.total is an int
    prev_chips = session.get("chips", {})
    chips_total = int(prev_chips.get("total", 100))
    chips = Chips(chips_total)
    chips.bet = bet_amount

    # *** FIX: Deduct the bet amount from the total chips at the start of the round ***
    chips.total -= chips.bet


    # Deal cards
    player_hand.add_card(deck.deal())
    player_hand.add_card(deck.deal())
    dealer_hand.add_card(deck.deal())
    dealer_hand.add_card(deck.deal())

    # Save the *real* dealer hand & other state in session
    session['deck'] = serialize_deck(deck)
    session['player'] = player_hand.serialize()
    session['dealer'] = dealer_hand.serialize() 
    session['chips'] = chips.serialize()

    # Build masked dealer hand for display (mask only in response)
    dealer_display = dealer_hand.serialize()
    dealer_display["cards"][0]["file"] = "back.png"
    dealer_display["value"] = "?"

    return jsonify({
        "player": player_hand.serialize(),
        "dealer": dealer_display, 
        "chips": chips.serialize()
    })


@app.route('/hit', methods=['POST'])
def hit():
    if not session.get("in_progress", False):
        return jsonify({"error": "Round not in progress"}), 400

    # Rebuild deck and player hand from session
    deck = Deck()
    deck.deck = deserialize_deck(session['deck'])

    player_hand = Hand()
    for c in session['player']['cards']:
        player_hand.add_card(Card(c['suit'], c['rank']))

    # Deal card
    card = deck.deal()
    player_hand.add_card(card)

    # Rebuild chips
    chips = Chips(session['chips']['total'])
    chips.bet = session['chips']['bet']

    # Persist state
    session['deck'] = serialize_deck(deck)
    session['player'] = player_hand.serialize()

    result = None
    dealer_display = None

    if player_hand.value > 21:  # bust
        chips.lose_bet()
        session['chips'] = chips.serialize()
        session['in_progress'] = False
        result = "Player busts! Dealer wins."

        # Reveal dealer's full hand for display since round ended
        dealer_display = session.get('dealer', {})
        # dealer_display should already be a serialize dict (suit/rank/file)
        # ensure it's up-to-date (keep as-is; it's saved as real hand at start)
    # Response includes player, chips and optionally result & dealer (if round ended)
    resp = {
        "player": player_hand.serialize(),
        "chips": chips.serialize(),
        "result": result
    }
    if dealer_display:
        resp["dealer"] = dealer_display

    return jsonify(resp)


@app.route('/stand', methods=['POST'])
def stand():
    if not session.get("in_progress", False):
        return jsonify({"error": "Round not in progress"}), 400

    # Rebuild deck
    deck = Deck()
    deck.deck = deserialize_deck(session['deck'])

    # Rebuild real dealer hand from session (session stores the real unmasked dealer)
    dealer_hand = Hand()
    for c in session['dealer']['cards']:
        dealer_hand.add_card(Card(c['suit'], c['rank']))

    # Dealer plays to 17+
    while dealer_hand.value < 17:
        dealer_hand.add_card(deck.deal())

    # Rebuild player hand
    player_hand = Hand()
    for c in session['player']['cards']:
        player_hand.add_card(Card(c['suit'], c['rank']))

    # Rebuild chips
    chips = Chips(session['chips']['total'])
    chips.bet = session['chips']['bet']

    # Determine outcome (this mutates chips accordingly)
    result = resolve_game(player_hand, dealer_hand, chips)

    # Persist updated state (dealer now has final cards, chips updated, deck updated)
    session['dealer'] = dealer_hand.serialize()
    session['deck'] = serialize_deck(deck)
    session['chips'] = chips.serialize()
    session['in_progress'] = False

    # Send full dealer hand (no mask)
    return jsonify({
        "dealer": dealer_hand.serialize(),
        "chips": chips.serialize(),
        "result": result
    })


if __name__ == '__main__':
    app.run(debug=True)
