#!/usr/bin/env python3
'''
'''
import os
# import pytz
import arrow
import click
from click.core import ParameterSource
from click.shell_completion import CompletionItem
from pathlib import Path
from datetime import datetime
import parsedatetime as pdt
from configparser import RawConfigParser

from rich.table import Table
from rich.console import Console

from titome.completions import add_completions

console = Console()


def date_test():
    cal = pdt.Calendar()
    now = datetime.now()
    console.print(cal.parseDT("today 10 pm", now))
    arw = arrow.get(cal.parseDT("today 10 pm", now)[0])
    console.print(arw.humanize())


def table_test():

    from rich.table import Table

    table = Table(title="Star Wars Movies")

    table.add_column("Released", justify="right", style="cyan", no_wrap=True)
    table.add_column("Title", style="magenta")
    table.add_column("Box Office", justify="right", style="green")

    table.add_row("Dec 20, 2019", "Star Wars: The Rise of Skywalker",
                  "$952,110,690")
    table.add_row("May 25, 2018", "Solo: A Star Wars Story",
                  "$393,151,347")
    table.add_row("Dec 15, 2017", "Star Wars Ep. V111: The Last Jedi",
                  "$1,332,539,889")
    table.add_row("Dec 16, 2016", "Rogue One: A Star Wars Story",
                  "$1,332,439,889")

    console.print(table)


def config_paths():
    '''
    Where to look for a config file if none is given, in order.
    '''
    ch = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / ".config"))
    return [ch / "titome" / "titome.cfg", Path.home() / ".titome.cfg"]


def get_config(filename):
    cfg = RawConfigParser()
    cfg.optionxform = lambda option: option

    try:
        path = Path(filename)
        cfg.read(path)
        return cfg
    except TypeError:
        pass

    xdg, old = config_paths()
    if xdg.exists():
        return get_config(xdg)
    if old.exists():
        return get_config(old)

    # print(f"no config found at {filename}, generating {xdg}")
    # make default, save and return

    # The time zones to care about.  'local' is implied.
    # Here we just set defaults if config file is not found.
    # Edit existing config file to add new ones.
    cfg["zones"] = {}
    cfg["zones"]["BNL"] = "US/Eastern"
    cfg["zones"]["FNAL"] = "US/Central"
    cfg["zones"]["LANL"] = "US/Mountain"
    cfg["zones"]["LBNL"] = "US/Pacific"
    cfg["zones"]["RAL"] = "Europe/London"
    cfg["zones"]["CERN"] = "Europe/Zurich"
    cfg["zones"]["KEK"] = "Japan"

    xdg.parent.mkdir(exist_ok=True, parents=True)
    with open(xdg, 'w') as fp:
        cfg.write(fp)

    return cfg


def parse_date(text):
    cal = pdt.Calendar()
    tt, rc = cal.parse(text, arrow.utcnow().timetuple())
    assert (rc)
    arw = arrow.get(tt)
    return arw.to("local")

    # console.print()
    # arw = arrow.get(cal.parseDT("today 10 pm", now)[0])
    # console.print(arw.humanize())


class DefaultGroup(click.Group):
    """A command that may instead run a subcommand named by its first argument.

    Any other arguments are parsed as for a plain click.Command.
    """
    allow_extra_args = False
    allow_interspersed_args = True
    collect_usage_pieces = click.Command.collect_usage_pieces

    def parse_args(self, ctx, args):
        if args and args[0] in self.commands:
            click.Command.parse_args(self, ctx, [])
            ctx.args = list(args)
            return ctx.args
        return click.Command.parse_args(self, ctx, args)

    def invoke(self, ctx):
        if not ctx.args:
            return click.Command.invoke(self, ctx)
        name, *args = ctx.args
        cmd = self.commands[name]
        # No parent context, else the usage shows "titome [WHEN]... <name>".
        with cmd.make_context(f"{ctx.info_name} {name}", args) as sub:
            return cmd.invoke(sub)


def complete_when(ctx, param, incomplete):
    """Offer the subcommands, but only as the first argument."""
    if any(ctx.get_parameter_source(name) != ParameterSource.DEFAULT
           for name in ctx.params):
        return []
    return [name for name in ctx.command.commands if name.startswith(incomplete)]


def complete_zones(ctx, param, incomplete):
    """Offer the config sections."""
    try:
        filename = ctx.params.get("config")
        if filename is None:  # get_config(None) may write a default file
            filename = next(p for p in config_paths() if p.exists())
        cfg = get_config(filename)
        return [CompletionItem(name, help=" ".join(cfg[name]))
                for name in cfg.sections()
                if name.startswith(incomplete) and " " not in name]
    except Exception:  # a traceback would garble the command line being typed
        return []


@click.command(cls=DefaultGroup, invoke_without_command=True)
@click.option("-c", "--config", default=None,
              type=click.Path(dir_okay=False, file_okay=True),
              help="Configuration file")
@click.option("-z", "--zones", default="zones",
              shell_complete=complete_zones,
              help="The config section to read")
@click.option("-t", "--times",
              default="9,10,11,12,13,14,15,16,17,18",
              help="Specific times to display")
@click.argument("when", nargs=-1, shell_complete=complete_when)
def main(config, zones, times, when):
    cfg = get_config(config)

    if when:
        when = ' '.join(when)
    else:
        when = "today"

    arw = parse_date(when)
    hours = [int(h) for h in times.split(",")]

    first = arw.replace(hour=hours[0])
    fmtstr = first.strftime('%A %m/%d %H:%M')
    human = first.humanize()
    table = Table(title=f'{when}: {fmtstr} ({human})')
    table.add_column("zone")
    for h in hours:
        table.add_column(str(h), justify="right")

    for label, zone in cfg[zones].items():
        hh = [str(arw.replace(hour=h).to(zone).hour) for h in hours]
        table.add_row(label, *hh)

    console.print(table)
    # console.rule(f'[bold red]{when}')


add_completions(main, "titome")


if __name__ == '__main__':
    main()
