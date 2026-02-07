# Cricket Player Auction System

A real-time, multi-user auction platform for conducting IPL-style cricket player auctions. Built with Flask and featuring synchronized bidding, animated wheel selection, and live updates.

## Features

### 🎯 Core Auction Features
- **Interactive Spinning Wheel** - Randomly select players with synchronized animation across all users
- **Real-time Bidding** - Live bid updates with automatic increment rules
- **Multi-user Support** - Multiple bidders can participate simultaneously
- **Auctioneer Control** - Password-protected role for managing the auction
- **30-Minute Timer** - Synchronized countdown timer that resets with each bid

### 🎨 User Interface
- **Tabbed Interface**
  - **Auction Tab** - Main bidding interface with wheel and controls
  - **Player Data Tab** - View remaining, skipped, and sold players with sortable tables
  - **Owners Tab** - Track each bidder's purchases, spending, and category quotas
- **Animated Sold Screen** - Professional gavel animation when players are sold
- **Fancy Confirmation Modals** - Beautiful UI for confirming sales

### 📊 Auction Management
- **Player Categories** - Batsman, Bowler, All-Rounder, Wicketkeeper
- **Category Quotas** - Min/max limits per category (e.g., 3-5 Batsmen)
- **Budget Tracking** - $60 purse per owner with real-time remaining balance
- **Bid History** - Complete logging of all bids to CSV files
- **Player Status** - Track sold, unsold (skipped), and removed players

### 🔐 Security & Access Control
- **User Authentication** - Login/registration system with password hashing
- **Session Management** - Secure session handling
- **Auctioneer Role** - Only auctioneer can spin wheel, skip, remove, or mark players as sold
- **Active User Tracking** - See who's currently online

## Installation

### Prerequisites
- Python 3.7 or higher
- pip (Python package manager)

### Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd <repository-name>
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**
   ```bash
   python3 app.py
   ```

4. **Access the application**
   - Open your browser and go to: `http://localhost:8000`
   - Default admin credentials: `admin` / `admin123`

## Configuration

### Auctioneer Password
The auctioneer password is stored in `auctioneer_password.txt`
- Default password: `auctionwc`
- Change this file to set a custom password

### Player List
Edit `players.csv` to customize the player list:
```csv
name,base_price,category
MS Dhoni,8.0,Wicketkeeper
Virat Kohli,10.0,Batsman
```

### Auction Rules
Current bidding increments (in `app.py`):
- Below $10: +$0.5 per bid
- $10-$20: +$1 per bid
- Above $20: +$5 per bid

### Category Quotas (in `templates/index.html`)
- **Batsman**: 3-5 players (min: 3, max: 5)
- **All-Rounder**: 2-3 players (min: 2, max: 3)
- **Wicketkeeper**: 1-3 players (min: 1, max: 3)
- **Bowler**: 3-5 players (min: 3, max: 5)

## Usage

### For Bidders

1. **Register/Login** - Create an account or log in
2. **Wait for Auctioneer** - Someone needs to claim the auctioneer role
3. **Watch the Wheel** - See which player is selected
4. **Place Bids** - Click the BID button to bid (disabled if you're the highest bidder)
5. **Track Progress** - Use tabs to see player data and owner standings

### For Auctioneer

1. **Claim Auctioneer** - Click "Claim Auctioneer" and enter password (`auctionwc`)
2. **Spin the Wheel** - Click SPIN to randomly select a player
3. **Manage Auction** - Use Skip Player, Remove Player, or SOLD buttons
4. **Confirm Sales** - Review and confirm when marking players as sold

## File Structure

```
.
├── app.py                      # Main Flask application
├── requirements.txt            # Python dependencies
├── auctioneer_password.txt     # Auctioneer password
├── players.csv                 # Available players list
├── users.csv                   # Registered users
├── sold_players.csv            # Sold players record
├── unsold_players.csv          # Skipped players record
├── removed_players.csv         # Removed players record
├── logs/                       # Bid history logs
└── templates/
    ├── index.html              # Main auction interface
    ├── login.html              # Login page
    └── register.html           # Registration page
```

## Data Files

### CSV Files
- **players.csv** - Players available for auction
- **sold_players.csv** - Record of all sold players with prices and winners
- **unsold_players.csv** - Players that were skipped
- **removed_players.csv** - Players removed from auction
- **users.csv** - User accounts (passwords are hashed)

### Logs
- **logs/bid_history_[player]_[timestamp].csv** - Bid-by-bid history for each player
- **logs/final_bid_history_[player]_[timestamp].csv** - Final bid history when sold

## Features in Detail

### Synchronized Wheel Spinning
When the auctioneer spins the wheel, all connected users see:
- The wheel spinning animation
- The wheel landing on the same player
- Player details updating simultaneously

### Smart Bidding Rules
- First bid is at base price (no increment)
- Subsequent bids increment automatically
- Highest bidder cannot bid again until someone else bids
- Bid button is disabled for current highest bidder

### Timer Synchronization
- 30-minute countdown timer
- Resets to 30:00 when anyone places a bid
- Synchronized across all users (updates every 2 seconds)
- Can be paused/resumed by auctioneer

### Owner Dashboard
Each owner's card shows:
- Total players purchased
- Total amount spent
- Remaining purse ($60 - spent)
- Category breakdown with color-coded status:
  - 🟢 Green = Minimum requirement met
  - 🔴 Red = Still needs more players in this category
- Sortable player list by category

## Troubleshooting

### Users not seeing updates
- Check that all users are on the same network
- Ensure the server is accessible at the correct IP/port
- Updates occur every 2 seconds via polling

### Timer not syncing
- Timer synchronizes via server every 2 seconds
- Small delays (1-2 seconds) are normal
- Refresh the page if timer seems stuck

### Wheel not spinning for other users
- Ensure all users have refreshed after the auctioneer spins
- Check browser console for JavaScript errors
- Verify network connectivity

## Technology Stack

- **Backend**: Python Flask
- **Frontend**: HTML, CSS, JavaScript (Vanilla)
- **Data Storage**: CSV files
- **Session Management**: Flask sessions with secure cookies
- **Real-time Updates**: HTTP polling (2-second intervals)

## Security Notes

⚠️ **Before deploying to production:**
1. Change the Flask secret key in `app.py`
2. Use environment variables for sensitive data
3. Implement HTTPS
4. Use a proper database instead of CSV files
5. Add rate limiting for API endpoints
6. Strengthen password requirements

## Contributing

This is a personal project. Feel free to fork and customize for your own auctions!

## License

[Add your license here]

## Credits

Built for conducting fun cricket player auctions with friends!
