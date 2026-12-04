"""Command-line interface for processing Numworx interaction data."""
# Set object names and other options to match your task.
import argparse
from numworx_parser import process_workbook


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input')
    parser.add_argument('output_dir')
    parser.add_argument('--points', nargs=2, default=['Lpoint', 'Rpoint'])
    parser.add_argument('--sheets', nargs='+', default=None)
    parser.add_argument('--axis', choices=['x', 'y'], default='y')
    parser.add_argument('--coordinate-source', choices=['event', 'object', 'world'], default='object')
    parser.add_argument('--canvas-height', type=float, default=None)
    args = parser.parse_args()
    result = process_workbook(args.input, args.output_dir, mode='dual_1d',
        coordinate_source=args.coordinate_source, point_ids=args.points,
        axis=args.axis, sheets=args.sheets, canvas_height=args.canvas_height,
        synchronize=True, export_excel=True, generate_plots=True)
    print(result.quality.to_string(index=False))


if __name__ == '__main__':
    main()
