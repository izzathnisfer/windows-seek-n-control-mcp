import sys
import time

def main():
    if len(sys.argv) < 2:
        print("Usage: python sleeper.py -<seconds>  OR  python sleeper.py <seconds>")
        sys.exit(1)
        
    arg = sys.argv[1]
    
    # Remove leading hyphen if present (e.g. -10 becomes 10)
    try:
        seconds = float(arg.lstrip('-'))
    except ValueError:
        print(f"Error: '{arg}' is not a valid number")
        sys.exit(1)
        
    print(f"Sleeping for {seconds} seconds...")
    time.sleep(seconds)
    print("Done!")

if __name__ == '__main__':
    main()
