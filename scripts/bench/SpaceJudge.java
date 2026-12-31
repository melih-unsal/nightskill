import com.google.inject.Guice;
import info.openrocket.core.document.*;
import info.openrocket.core.file.GeneralRocketLoader;
import info.openrocket.core.motor.*;
import info.openrocket.core.plugin.PluginModule;
import info.openrocket.core.rocketcomponent.*;
import info.openrocket.core.simulation.*;
import info.openrocket.core.startup.Application;
import info.openrocket.swing.startup.GuiModule;
import java.io.File;
import java.util.*;

/** Reads a design of OpenRocket, checks the rules of space.py and flies it with the simulator. Prints "JUDGE {json}". */
public class SpaceJudge {
    public static void main(String[] a) throws Exception {
        GuiModule gui = new GuiModule();
        Application.setInjector(Guice.createInjector(gui, new PluginModule()));
        gui.startLoader();
        Application.getThrustCurveMotorSetDatabase();
        OpenRocketDocument doc = new GeneralRocketLoader(new File(a[0])).load();
        Rocket rocket = doc.getRocket();
        Simulation sim = doc.getSimulations().get(0);
        FlightConfigurationId id = sim.getFlightConfigurationId();
        List<String> broken = new ArrayList<>(), motors = new ArrayList<>();
        int stages = 0, parts = 0;
        for (RocketComponent c : rocket) {
            parts++;
            if (c instanceof AxialStage) stages++;
            if (c.isMassOverridden() || c.isCGOverridden() || c.isCDOverridden()) broken.add(c.getName() + ": a value is overridden");
            if (c instanceof SymmetricComponent && ((SymmetricComponent) c).getThickness() < 0.00099 && !((SymmetricComponent) c).isFilled())
                broken.add(c.getName() + ": the wall is thinner than 0.1 cm");
            if (c instanceof FinSet && ((FinSet) c).getThickness() < 0.00299) broken.add(c.getName() + ": the fins are thinner than 0.3 cm");
            if (c instanceof FinSet && ((FinSet) c).getFinCount() < 3) broken.add(c.getName() + ": fewer than 3 fins");
            if (c instanceof MotorMount && ((MotorMount) c).isMotorMount()) {
                MotorConfiguration mc = ((MotorMount) c).getMotorConfig(id);
                Motor m = mc == null ? null : mc.getMotor();
                if (m == null) continue;
                double wide = c instanceof BodyTube ? ((BodyTube) c).getInnerRadius() * 2 : ((InnerTube) c).getInnerRadius() * 2;
                motors.add(String.format(Locale.ROOT, "%s in %s (%.0f x %.0f mm, tube %.0f x %.0f mm)", m.getDesignation(), c.getName(),
                        m.getDiameter() * 1000, m.getLength() * 1000, wide * 1000, c.getLength() * 1000));
                if (m.getDiameter() > wide + 0.0005) broken.add(c.getName() + ": the motor is wider than the tube");
                if (m.getLength() + 0.0995 > c.getLength()) broken.add(c.getName() + ": the tube is not 10 cm longer than the motor");
            }
        }
        if (stages != 2) broken.add("it has " + stages + " stages");
        if (motors.size() != 2) broken.add("it has " + motors.size() + " motors");
        SimulationOptions o = sim.getOptions();
        String conditions = String.format(Locale.ROOT, "wind %.1f m/s, rod %.1f m, site %.0f m", o.getWindSpeedAverage(), o.getLaunchRodLength(), o.getLaunchAltitude());
        sim.simulate();
        FlightData d = sim.getSimulatedData();
        StringBuilder s = new StringBuilder("JUDGE {");
        s.append(String.format(Locale.ROOT, "\"apogee_m\": %.0f, \"max_mach\": %.2f, \"off_rod_ms\": %.1f, ", d.getMaxAltitude(), d.getMaxMachNumber(), d.getLaunchRodVelocity()));
        s.append("\"parts\": " + parts + ", ").append("\"conditions\": ").append(text(conditions)).append(", \"motors\": ").append(list(motors)).append(", \"broken_rules\": ").append(list(broken));
        List<String> told = new ArrayList<>();
        for (Object w : sim.getSimulatedWarnings()) told.add(w.toString());
        System.out.println(s.append(", \"warnings\": ").append(list(told)).append("}"));
        System.exit(0);
    }

    static String text(String t) {
        return "\"" + t.replace("\\", "\\\\").replace("\"", "'").replace("\n", " ") + "\"";
    }

    static String list(List<String> all) {
        StringJoiner j = new StringJoiner(", ", "[", "]");
        for (String t : all) j.add(text(t));
        return j.toString();
    }
}
