from flask import Flask, render_template, jsonify, request, session, redirect, url_for
from datetime import datetime
import threading
import csv
import os
import hashlib
import random
import shutil

import os
import secrets

app = Flask(__name__)
# Generate secure secret key
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))

# Session configuration for better isolation
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour

# Create necessary directories
if not os.path.exists('logs'):
    os.makedirs('logs')

# Create required CSV files if they don't exist
required_files = {
    'users.csv': ['username', 'password'],
    'sold_players.csv': ['Player', 'Team', 'Category', 'Base Price', 'Sold Price', 'Winner', 'Sold Time'],
    'unsold_players.csv': ['Player', 'Team', 'Category', 'Base Price', 'Time'],
    'removed_players.csv': ['Player', 'Team', 'Category', 'Base Price', 'Time']
}

for filename, headers in required_files.items():
    if not os.path.exists(filename):
        with open(filename, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(headers)
            if filename == 'users.csv':
                # Create default admin user
                writer.writerow(['admin', hashlib.sha256('admin123'.encode()).hexdigest()])

class AuctionState:
    def __init__(self):
        self.current_bid = 0
        self.last_bidder = None
        self.last_bid_time = None
        self.bid_history = []
        self.timer_active = True
        self.lock = threading.Lock()
        self.active_users = set()
        self.user_last_seen = {}  # Track when users were last active
        self.csv_filename = None
        self.players = []
        self.current_player_name = None
        self.current_player_category = None
        self.current_player_base_price = None
        self.current_player_team = None  # Add team field
        self.wheel_spinning = False
        self.wheel_rotation = 0
        self.wheel_selected_player = None  # Store selected player name
        self.wheel_spin_end_time = None
        self.auctioneer = None  # Current auctioneer username
        self.sold_event = None  # Store sold event for broadcasting
        self.timer_end_time = None  # When the timer should end
        self.initialize_csv()
        self.load_players()
    
    def load_auctioneer_password(self):
        try:
            with open('auctioneer_password.txt', 'r') as f:
                return f.read().strip()
        except FileNotFoundError:
            return 'auctionwc'  # Default password

    def initialize_csv(self):
        if not os.path.exists('sold_players.csv'):
            with open('sold_players.csv', 'w', newline='') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(['Player', 'Team', 'Category', 'Base Price', 'Sold Price', 'Winner', 'Sold Time'])

    def create_bid_history_csv(self, player_name):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_filename = f'logs/bid_history_{player_name}_{timestamp}.csv'
        with open(self.csv_filename, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(['Timestamp', 'Bidder', 'Amount'])

    def log_bid_to_csv(self, bid_info):
        if self.csv_filename:
            with open(self.csv_filename, 'a', newline='') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow([
                    bid_info['time'],
                    bid_info['bidder'],
                    bid_info['amount']
                ])

    def clear_bid_history(self):
        self.bid_history = []
        self.last_bidder = None
        self.last_bid_time = None
        self.current_bid = 0
        self.current_player_name = None
        self.current_player_category = None
        self.current_player_base_price = None
        self.current_player_team = None  # Clear team

    def load_players(self):
        try:
            with open('players.csv', 'r') as csvfile:
                reader = csv.DictReader(csvfile)
                self.players = list(reader)
        except FileNotFoundError:
            self.players = [
                {'name': 'Virat Kohli', 'base_price': '10.0', 'category': 'Batsman'},
                {'name': 'Rohit Sharma', 'base_price': '10.0', 'category': 'Batsman'},
                {'name': 'MS Dhoni', 'base_price': '8.0', 'category': 'Wicketkeeper'}
            ]
            self.save_players()

    def save_players(self):
        with open('players.csv', 'w', newline='') as csvfile:
            if self.players:
                writer = csv.DictWriter(csvfile, fieldnames=['name', 'base_price', 'category', 'team'])
                writer.writeheader()
                writer.writerows(self.players)

    def remove_player(self, player_name):
        self.players = [p for p in self.players if p['name'] != player_name]
        self.save_players()

auction = AuctionState()

def check_user_credentials(username, password):
    with open('users.csv', 'r') as csvfile:
        reader = csv.DictReader(csvfile)
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        return any(row['username'].lower() == username.lower() and row['password'] == hashed_password 
                  for row in reader)

def register_new_user(username, password):
    with open('users.csv', 'r') as csvfile:
        reader = csv.DictReader(csvfile)
        if any(row['username'].lower() == username.lower() for row in reader):
            return False

    with open('users.csv', 'a', newline='') as csvfile:
        writer = csv.writer(csvfile)
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        writer.writerow([username, hashed_password])
    return True

@app.route('/')
def home():
    if 'username' not in session:
        return render_template('login.html')
    # Add user to active users when they view the page
    auction.active_users.add(session['username'])
    return render_template('index.html', 
                         current_bid=auction.current_bid, 
                         username=session['username'])

@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    
    if check_user_credentials(username, password):
        session['username'] = username
        auction.active_users.add(username)
        return redirect(url_for('home'))
    return render_template('login.html', error="Invalid credentials")

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not username or not password:
            return render_template('register.html', error="All fields are required")
        
        if password != confirm_password:
            return render_template('register.html', error="Passwords do not match")

        if register_new_user(username, password):
            # FIX: Set session after successful registration
            session['username'] = username
            auction.active_users.add(username)
            return redirect(url_for('home'))
        return render_template('register.html', error="Username already exists")

    return render_template('register.html')

@app.route('/logout')
def logout():
    username = session.pop('username', None)
    if username:
        auction.active_users.discard(username)
    return redirect(url_for('home'))

@app.route('/get_players')
def get_players():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    return jsonify({"players": auction.players})

@app.route('/get_sold_players')
def get_sold_players():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    players = []
    try:
        with open('sold_players.csv', 'r') as csvfile:
            reader = csv.DictReader(csvfile)
            players = list(reader)
    except FileNotFoundError:
        pass
    
    return jsonify({"players": players})

@app.route('/get_skipped_players')
def get_skipped_players():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    players = []
    try:
        with open('unsold_players.csv', 'r') as csvfile:
            reader = csv.DictReader(csvfile)
            players = list(reader)
    except FileNotFoundError:
        pass
    
    return jsonify({"players": players})

@app.route('/get_teams_data')
def get_teams_data():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    teams = {}
    
    # First, add all active users with empty teams
    for user in auction.active_users:
        teams[user] = {
            'players': [],
            'count': 0,
            'total_spent': 0.0,
            'categories': {}
        }
    
    # Then, load sold players and update teams
    try:
        with open('sold_players.csv', 'r') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                winner = row['Winner']
                if winner not in teams:
                    # Add inactive users who have purchased players
                    teams[winner] = {
                        'players': [],
                        'count': 0,
                        'total_spent': 0.0,
                        'categories': {}
                    }
                teams[winner]['players'].append(row)
                teams[winner]['count'] += 1
                teams[winner]['total_spent'] += float(row['Sold Price'])
                
                # Track category counts
                category = row['Category']
                if category not in teams[winner]['categories']:
                    teams[winner]['categories'][category] = 0
                teams[winner]['categories'][category] += 1
    except FileNotFoundError:
        pass
    
    return jsonify({"teams": teams})

@app.route('/get_player_details')
def get_player_details():
    player_name = request.args.get('name')
    if not player_name:
        return jsonify({"error": "Player name required"}), 400

    for player in auction.players:
        if player['name'] == player_name:
            # Clear previous bid history first
            auction.clear_bid_history()
            
            # Then set new player details
            auction.current_player_name = player_name
            auction.current_player_category = player['category']
            auction.current_player_team = player.get('team', 'N/A')  # Get team
            base_price = float(player['base_price'])
            auction.current_player_base_price = base_price
            auction.current_bid = base_price
            auction.create_bid_history_csv(player_name)
            
            return jsonify({
                "base_price": base_price,
                "category": player['category'],
                "team": auction.current_player_team,  # Include team
                "current_bid": base_price
            })
    
    return jsonify({"error": "Player not found"}), 404

@app.route('/skip_player', methods=['POST'])
def skip_player():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json
    player_name = data.get('player')
    category = data.get('category')
    base_price = data.get('basePrice')

    if not all([player_name, category, base_price]):
        return jsonify({"error": "Missing required data"}), 400

    # Add to unsold_players.csv
    with open('unsold_players.csv', 'a', newline='') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow([
            player_name,
            auction.current_player_team or 'N/A',  # Add team
            category,
            base_price,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ])

    # Remove from available players
    auction.remove_player(player_name)
    return jsonify({"success": True})

@app.route('/remove_player', methods=['POST'])
def remove_player():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json
    player_name = data.get('player')
    category = data.get('category')
    base_price = data.get('basePrice')

    if not all([player_name, category, base_price]):
        return jsonify({"error": "Missing required data"}), 400

    # Add to removed_players.csv
    with open('removed_players.csv', 'a', newline='') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow([
            player_name,
            auction.current_player_team or 'N/A',  # Add team
            category,
            base_price,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ])

    # Remove from available players
    auction.remove_player(player_name)
    return jsonify({"success": True})

@app.route('/set_custom_bid', methods=['POST'])
def set_custom_bid():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401

    with auction.lock:
        username = session['username']
        if username not in auction.active_users:
            return jsonify({"error": "Invalid user"}), 400

        # Prevent the current highest bidder from bidding again
        if auction.last_bidder == username:
            return jsonify({"error": "You are already the highest bidder"}), 400

        data = request.get_json()
        custom_amount = data.get('amount')
        
        if custom_amount is None:
            return jsonify({"error": "No amount provided"}), 400
        
        try:
            custom_amount = float(custom_amount)
        except ValueError:
            return jsonify({"error": "Invalid amount"}), 400
        
        # Validate that custom bid is higher than current bid
        if custom_amount <= auction.current_bid:
            return jsonify({"error": f"Bid must be higher than current bid of ${auction.current_bid:.1f}"}), 400
        
        # Validate that custom bid is at least the base price
        if auction.current_player_base_price and custom_amount < auction.current_player_base_price:
            return jsonify({"error": f"Bid must be at least the base price of ${auction.current_player_base_price:.1f}"}), 400
        
        auction.current_bid = custom_amount
        
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        bid_info = {
            'amount': auction.current_bid,
            'bidder': username,
            'time': current_time
        }
        
        auction.log_bid_to_csv(bid_info)
        auction.bid_history.append(bid_info)
        auction.last_bidder = username
        auction.last_bid_time = current_time
        
        # Reset timer to 30 seconds
        auction.timer_end_time = datetime.now().timestamp() + 30
        
        if len(auction.bid_history) > 50:
            auction.bid_history.pop(0)
        
        return jsonify({
            "count": auction.current_bid,
            "last_bidder": auction.last_bidder,
            "bid_history": auction.bid_history,
            "timer_active": auction.timer_active
        })

@app.route('/delete_bid', methods=['POST'])
def delete_bid():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401

    with auction.lock:
        username = session['username']
        
        # Only auctioneer can delete bids
        if auction.auctioneer != username:
            return jsonify({"error": "Only the auctioneer can delete bids"}), 403

        data = request.get_json()
        bid_index = data.get('bid_index')
        
        if bid_index is None or bid_index < 0 or bid_index >= len(auction.bid_history):
            return jsonify({"error": "Invalid bid index"}), 400
        
        # Remove the bid from history
        deleted_bid = auction.bid_history.pop(bid_index)
        
        # Update current bid and last bidder based on remaining history
        if len(auction.bid_history) > 0:
            # Set to the most recent bid
            latest_bid = auction.bid_history[-1]
            auction.current_bid = latest_bid['amount']
            auction.last_bidder = latest_bid['bidder']
            auction.last_bid_time = latest_bid['time']
        else:
            # No bids left, reset to base price
            if auction.current_player_base_price:
                auction.current_bid = auction.current_player_base_price
            else:
                auction.current_bid = 0
            auction.last_bidder = None
            auction.last_bid_time = None
        
        return jsonify({
            "success": True,
            "deleted_bid": deleted_bid,
            "count": auction.current_bid,
            "last_bidder": auction.last_bidder,
            "bid_history": auction.bid_history,
            "timer_active": auction.timer_active
        })

@app.route('/increment')
def increment():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401

    with auction.lock:
        username = session['username']
        if username not in auction.active_users:
            return jsonify({"error": "Invalid user"}), 400

        # Prevent the current highest bidder from bidding again
        if auction.last_bidder == username:
            return jsonify({"error": "You are already the highest bidder"}), 400

        # Only increment if there's already a bid (not the first bid)
        if len(auction.bid_history) > 0:
            if auction.current_bid < 10:
                auction.current_bid += 0.5
            else:
                auction.current_bid += 1
        # If it's the first bid, current_bid stays at base price
        
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        bid_info = {
            'amount': auction.current_bid,
            'bidder': username,
            'time': current_time
        }
        
        auction.log_bid_to_csv(bid_info)
        auction.bid_history.append(bid_info)
        auction.last_bidder = username
        auction.last_bid_time = current_time
        
        # Reset timer to 30 seconds
        auction.timer_end_time = datetime.now().timestamp() + 30
        
        if len(auction.bid_history) > 50:
            auction.bid_history.pop(0)
        
        return jsonify({
            "count": auction.current_bid,
            "last_bidder": auction.last_bidder,
            "bid_history": auction.bid_history,
            "timer_active": auction.timer_active
        })

@app.route('/toggle_timer')
def toggle_timer():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    with auction.lock:
        auction.timer_active = not auction.timer_active
        return jsonify({"timer_active": auction.timer_active})

@app.route('/get_current_bid')
def get_current_bid():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    # Calculate remaining time
    time_left = 0
    if auction.timer_end_time:
        time_left = max(0, int(auction.timer_end_time - datetime.now().timestamp()))
    
    # Calculate user's remaining purse
    username = session['username']
    total_spent = 0.0
    try:
        if os.path.exists('sold_players.csv'):
            with open('sold_players.csv', 'r') as csvfile:
                reader = csv.DictReader(csvfile)
                for row in reader:
                    if row['Winner'] == username:
                        total_spent += float(row['Sold Price'])
    except Exception as e:
        print(f"Error calculating purse: {e}")
    
    remaining_purse = 110.0 - total_spent
    
    return jsonify({
        "count": auction.current_bid,
        "last_bidder": auction.last_bidder,
        "bid_history": auction.bid_history,
        "timer_active": auction.timer_active,
        "current_player_name": auction.current_player_name,
        "current_player_category": auction.current_player_category,
        "current_player_team": auction.current_player_team,  # Include team
        "current_player_base_price": auction.current_player_base_price,
        "wheel_spinning": auction.wheel_spinning,
        "wheel_rotation": auction.wheel_rotation,
        "wheel_selected_player": auction.wheel_selected_player,
        "sold_event": auction.sold_event,
        "time_left": time_left,
        "remaining_purse": remaining_purse,
        "total_spent": total_spent
    })

@app.route('/spin_wheel', methods=['POST'])
def spin_wheel():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    data = request.json
    rotation = data.get('rotation')
    selected_player = data.get('selected_player')
    
    with auction.lock:
        auction.wheel_spinning = True
        auction.wheel_rotation = rotation
        auction.wheel_selected_player = selected_player
        
    return jsonify({"success": True})

@app.route('/wheel_spin_complete', methods=['POST'])
def wheel_spin_complete():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    with auction.lock:
        auction.wheel_spinning = False
        auction.wheel_selected_player = None
        
    return jsonify({"success": True})

@app.route('/mark_as_sold', methods=['POST'])
def mark_as_sold():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json
    player_name = data.get('player')
    sold_price = data.get('amount')
    winner = data.get('winner')
    category = data.get('category')
    base_price = data.get('basePrice')

    if not all([player_name, sold_price, winner]):
        return jsonify({"error": "Missing required data"}), 400

    # Broadcast sold event to all users
    auction.sold_event = {
        'player': player_name,
        'category': category,
        'price': sold_price,
        'winner': winner,
        'timestamp': datetime.now().isoformat()
    }

    with open('sold_players.csv', 'a', newline='') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow([
            player_name,
            auction.current_player_team or 'N/A',  # Add team
            category,
            base_price,
            sold_price,
            winner,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ])

    if auction.csv_filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        final_filename = f'logs/final_bid_history_{player_name}_{timestamp}.csv'
        shutil.copy2(auction.csv_filename, final_filename)

    auction.clear_bid_history()
    auction.csv_filename = None
    auction.remove_player(player_name)

    return jsonify({"success": True})

@app.route('/get_active_users')
def get_active_users():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    # Update last seen time for current user
    username = session['username']
    auction.user_last_seen[username] = datetime.now()
    auction.active_users.add(username)
    
    # Remove users who haven't been seen in 15 seconds
    current_time = datetime.now()
    inactive_users = [
        user for user, last_seen in auction.user_last_seen.items()
        if (current_time - last_seen).total_seconds() > 15
    ]
    for user in inactive_users:
        auction.active_users.discard(user)
        del auction.user_last_seen[user]
        # Release auctioneer role if they disconnect
        if auction.auctioneer == user:
            auction.auctioneer = None
    
    return jsonify({
        "users": list(auction.active_users),
        "current_user": session['username']
    })

@app.route('/claim_auctioneer', methods=['POST'])
def claim_auctioneer():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    data = request.json
    password = data.get('password', '')
    correct_password = auction.load_auctioneer_password()
    
    if password == correct_password:
        auction.auctioneer = session['username']
        return jsonify({"success": True, "auctioneer": auction.auctioneer})
    else:
        return jsonify({"error": "Incorrect password"}), 403

@app.route('/get_auctioneer')
def get_auctioneer():
    if 'username' not in session:
        return jsonify({"error": "Not logged in"}), 401
    
    return jsonify({
        "auctioneer": auction.auctioneer,
        "is_auctioneer": session['username'] == auction.auctioneer
    })

@app.route('/check_session')
def check_session():
    return jsonify({
        "logged_in": 'username' in session,
        "username": session.get('username', None)
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8000)

